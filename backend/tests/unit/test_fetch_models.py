"""./meetwise fetch-models: downloads the speech (and speaker) models once (no real downloads)."""

import sys
from types import ModuleType
from unittest.mock import patch

import pytest

from scripts import fetch_models


class S:
    def __init__(self, stt="faster-whisper", diar="off", token=""):
        from pydantic import SecretStr

        self.stt_provider = stt
        self.stt_diarization = diar
        self.faster_whisper_model = "tiny"
        self.diarization_model = "pyannote/x"
        self.hf_token = SecretStr(token)


def fake_pyannote(result=object(), error=None, calls=None):
    class Pipeline:
        @staticmethod
        def from_pretrained(model, token=None):
            if calls is not None:
                calls.append((model, token))
            if error:
                raise error
            return result

    m = ModuleType("pyannote.audio")
    m.Pipeline = Pipeline
    return {"pyannote": ModuleType("pyannote"), "pyannote.audio": m}


@pytest.fixture
def whisper_ok():
    with patch("faster_whisper.utils.download_model", return_value="/models/x") as dl:
        yield dl


def test_speech_model_only_when_speaker_detection_is_off(whisper_ok, capsys) -> None:
    with patch.object(fetch_models, "get_settings", return_value=S()):
        assert fetch_models.main() == 0
    whisper_ok.assert_called_once_with("tiny")
    assert "skipped" in capsys.readouterr().out


def test_fetches_the_gated_speaker_model_with_the_token(whisper_ok, monkeypatch) -> None:
    monkeypatch.delenv("PYANNOTE_METRICS_ENABLED", raising=False)
    calls: list = []
    with (
        patch.object(fetch_models, "get_settings", return_value=S(diar="pyannote", token="hf-x")),
        patch.dict(sys.modules, fake_pyannote(calls=calls)),
    ):
        assert fetch_models.main() == 0
    assert calls == [("pyannote/x", "hf-x")]
    import os

    assert os.environ["PYANNOTE_METRICS_ENABLED"] == "false"


@pytest.mark.parametrize(
    "modules",
    [
        fake_pyannote(result=None),  # gated, no access
        fake_pyannote(error=RuntimeError("401 Unauthorized")),
        {"pyannote": None, "pyannote.audio": None},  # not installed
    ],
)
def test_speaker_model_problems_fail_with_a_hint(whisper_ok, modules, capsys) -> None:
    with (
        patch.object(fetch_models, "get_settings", return_value=S(diar="pyannote", token="hf-x")),
        patch.dict(sys.modules, modules),
    ):
        assert fetch_models.main() == 1
    assert "FAIL" in capsys.readouterr().out


def test_cloud_provider_has_nothing_to_fetch(capsys) -> None:
    with patch.object(fetch_models, "get_settings", return_value=S(stt="assemblyai")):
        assert fetch_models.main() == 0
    assert "no local models" in capsys.readouterr().out
