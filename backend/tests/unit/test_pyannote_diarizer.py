"""STT-03 local speaker detection: pyannote wrapper and faster-whisper wiring (no real models)."""

import os
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.services.diarization import SpeakerTurn
from app.services.providers import faster_whisper as fw
from app.services.providers import pyannote_diarizer as pd
from app.services.providers.faster_whisper import FasterWhisperProvider

try:  # the "diarization" extra; import once: torch cannot be re-imported in one process
    import torch
except ImportError:  # pragma: no cover - image without the extra
    torch = None
needs_torch = pytest.mark.skipif(torch is None, reason="diarization extra not installed")


class FakeAnnotation:
    def __init__(self, tracks):
        self.tracks = tracks

    def itertracks(self, yield_label=False):
        for start, end, label in self.tracks:
            yield SimpleNamespace(start=start, end=end), None, label


def fake_pyannote(output, calls):
    class Pipeline:
        @staticmethod
        def from_pretrained(model, token=None):
            calls.append((model, token))
            return lambda file: (calls.append(file["sample_rate"]), output)[1]

    module = ModuleType("pyannote.audio")
    module.Pipeline = Pipeline
    return {"pyannote": ModuleType("pyannote"), "pyannote.audio": module}


@pytest.fixture(autouse=True)
def fresh_cache(monkeypatch):
    pd._PIPELINES.clear()
    monkeypatch.delenv("PYANNOTE_METRICS_ENABLED", raising=False)
    yield
    pd._PIPELINES.clear()


@needs_torch
def test_diarize_turns_telemetry_off_and_cached() -> None:
    calls: list = []
    out = SimpleNamespace(
        exclusive_speaker_diarization=FakeAnnotation(
            [(0.0, 1.5, "SPEAKER_00"), (1.5, 3.25, "SPEAKER_01")]
        )
    )
    d = pd.PyannoteDiarizer(model="m", token="hf-test")
    with patch.dict(sys.modules, fake_pyannote(out, calls)):
        turns = d.diarize(np.zeros(16_000, dtype=np.float32))
        d.diarize(np.zeros(16_000, dtype=np.float32))
    assert turns == [SpeakerTurn(0, 1500, "SPEAKER_00"), SpeakerTurn(1500, 3250, "SPEAKER_01")]
    assert os.environ["PYANNOTE_METRICS_ENABLED"] == "false"  # no telemetry (zero egress)
    assert calls.count(("m", "hf-test")) == 1  # pipeline loaded once per process
    assert calls.count(16_000) == 2


@needs_torch
def test_older_pipelines_returning_an_annotation_work() -> None:
    calls: list = []
    with patch.dict(sys.modules, fake_pyannote(FakeAnnotation([(0, 1, "A")]), calls)):
        assert pd.PyannoteDiarizer().diarize(np.zeros(10, dtype=np.float32)) == [
            SpeakerTurn(0, 1000, "A")
        ]


def test_missing_package_or_gated_model_is_unavailable(monkeypatch) -> None:
    with patch.dict(sys.modules, {"pyannote": None, "pyannote.audio": None}):
        with pytest.raises(pd.DiarizationUnavailable):
            pd._load_pipeline("m", None, offline=False)

    class Gated:
        @staticmethod
        def from_pretrained(model, token=None):
            return None

    module = ModuleType("pyannote.audio")
    module.Pipeline = Gated
    with patch.dict(sys.modules, {"pyannote": ModuleType("pyannote"), "pyannote.audio": module}):
        with pytest.raises(pd.DiarizationUnavailable):
            pd._load_pipeline("gated", None, offline=False)


def test_offline_mode_blocks_hub_downloads(monkeypatch) -> None:
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    with patch.dict(sys.modules, fake_pyannote(FakeAnnotation([]), [])):
        pd._load_pipeline("m", None, offline=True)
    import huggingface_hub.constants as hf_constants

    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert hf_constants.is_offline_mode() is True  # effective even after the library was imported
    monkeypatch.setattr(hf_constants, "HF_HUB_OFFLINE", False)


def _provider(diarizer=None):
    p = FasterWhisperProvider(model_size_or_path="tiny", diarizer=diarizer)
    model = MagicMock()
    model.transcribe.return_value = (
        [
            SimpleNamespace(start=0.0, end=2.0, text=" Hello team."),
            SimpleNamespace(start=2.5, end=4.0, text=" Thanks, Priya."),
        ],
        SimpleNamespace(duration=4.0),
    )
    p._model = model
    return p, model


def test_speakers_are_assigned_when_a_diarizer_is_set() -> None:
    diarizer = MagicMock()
    diarizer.diarize.return_value = [
        SpeakerTurn(0, 2200, "SPEAKER_01"),
        SpeakerTurn(2200, 4000, "SPEAKER_00"),
    ]
    p, model = _provider(diarizer)
    samples = np.zeros(64_000, dtype=np.float32)
    with patch("faster_whisper.audio.decode_audio", return_value=samples):
        result = p._transcribe_sync(b"audio")
    assert [u.speaker for u in result.utterances] == ["Speaker 1", "Speaker 2"]
    assert model.transcribe.call_args.args[0] is samples  # decoded once, shared
    assert diarizer.diarize.call_args.args[0] is samples


def test_diarization_failure_keeps_one_speaker() -> None:
    diarizer = MagicMock()
    diarizer.diarize.side_effect = RuntimeError("model download blocked")
    p, _ = _provider(diarizer)
    with patch("faster_whisper.audio.decode_audio", return_value=np.zeros(10, dtype=np.float32)):
        result = p._transcribe_sync(b"audio")
    assert {u.speaker for u in result.utterances} == {"Speaker 1"}
    assert len(result.utterances) == 2


def test_without_a_diarizer_the_file_path_goes_straight_to_whisper() -> None:
    p, model = _provider()
    result = p._transcribe_sync(b"audio")
    assert isinstance(model.transcribe.call_args.args[0], str)
    assert {u.speaker for u in result.utterances} == {"Speaker 1"}


def test_settings_wire_the_diarizer() -> None:
    from app.core.config import Settings
    from app.services.providers import get_stt_provider

    base = {"stt_provider": "faster-whisper", "supabase_jwt_secret": "x" * 40}
    off = get_stt_provider(Settings(**base))
    assert isinstance(off, fw.FasterWhisperProvider) and off.diarizer is None
    on = get_stt_provider(
        Settings(**base, stt_diarization="pyannote", hf_token="hf-test", airgapped=True)
    )
    assert isinstance(on.diarizer, pd.PyannoteDiarizer)
    assert (on.diarizer.token, on.diarizer.offline) == ("hf-test", True)
    assert on.diarizer.model == "pyannote/speaker-diarization-community-1"


def test_noisy_library_warnings_are_hidden() -> None:
    """The torchcodec warning starts with a newline; the filters must still match it."""
    import warnings

    def noisy_pyannote():
        class Pipeline:
            @staticmethod
            def from_pretrained(model, token=None):
                def run(file):
                    warnings.warn("std(): degrees of freedom is <= 0.", UserWarning)
                    return FakeAnnotation([])

                return run

        m = ModuleType("pyannote.audio")
        m.Pipeline = Pipeline
        return {"pyannote": ModuleType("pyannote"), "pyannote.audio": m}

    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        with patch.dict(sys.modules, noisy_pyannote()):
            if torch is not None:
                pd.PyannoteDiarizer().diarize(np.zeros(10, dtype=np.float32))
        warnings.filterwarnings("ignore", message=r"(?s).*torchcodec")
        warnings.warn("\ntorchcodec is not installed correctly", UserWarning)
    assert not [w for w in seen if "torchcodec" in str(w.message) or "degrees" in str(w.message)]
