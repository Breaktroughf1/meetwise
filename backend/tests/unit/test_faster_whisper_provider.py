"""Tests for FasterWhisper local speech-to-text provider (offline air-gapped transcription)."""

import asyncio
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.services.providers.base import ProviderError
from app.services.providers.faster_whisper import FasterWhisperProvider

pytestmark = pytest.mark.asyncio


def fake_segment(start: float, end: float, text: str):
    return SimpleNamespace(start=start, end=end, text=text)


async def test_faster_whisper_submit_and_poll_success() -> None:
    provider = FasterWhisperProvider(model_size_or_path="large-v3-turbo")

    mock_segments = [
        fake_segment(0.5, 3.2, " Hello team, welcome to the sprint review."),
        fake_segment(3.5, 7.8, " Today we are reviewing the offline capabilities."),
    ]
    mock_info = SimpleNamespace(duration=8.0)

    mock_model = MagicMock()
    mock_model.transcribe.return_value = (mock_segments, mock_info)
    provider._model = mock_model

    fake_audio = b"fake-audio-bytes-for-test"
    job_id = await provider.submit(fake_audio, word_hints=["sprint", "offline"])
    assert job_id is not None

    # Poll until ready
    result = None
    for _ in range(50):
        result = await provider.poll(job_id)
        if result is not None:
            break
        await asyncio.sleep(0.01)

    assert result is not None
    assert result.duration_seconds == 8
    assert len(result.utterances) == 2
    assert result.utterances[0].start_ms == 500
    assert result.utterances[0].end_ms == 3200
    assert result.utterances[0].text == "Hello team, welcome to the sprint review."
    assert result.utterances[1].start_ms == 3500
    assert result.utterances[1].end_ms == 7800
    assert result.utterances[1].text == "Today we are reviewing the offline capabilities."


async def test_faster_whisper_load_failure() -> None:
    provider = FasterWhisperProvider(model_size_or_path="nonexistent-model")
    with patch("builtins.__import__", side_effect=ImportError("faster_whisper not found")):
        with pytest.raises(ProviderError) as exc_info:
            provider._load_model()
        assert exc_info.value.code == "E-STT-01"
        assert "not installed" in str(exc_info.value)


async def test_faster_whisper_poll_unknown_job() -> None:
    provider = FasterWhisperProvider()
    with pytest.raises(ProviderError) as exc_info:
        await provider.poll("unknown-job-id")
    assert exc_info.value.code == "E-STT-01"


async def test_falls_back_to_cpu_when_the_gpu_is_unusable() -> None:
    cpu_model = MagicMock()
    loads: list[tuple[str, str]] = []

    def load(model, device, compute_type):
        loads.append((device, compute_type))
        if device == "cuda":
            raise RuntimeError("CUDA driver version is insufficient")
        return cpu_model

    provider = FasterWhisperProvider(device="cuda", compute_type="int8_float16")
    with patch("app.services.providers.faster_whisper._load_whisper", side_effect=load):
        assert provider._load_model() is cpu_model
    assert loads == [("cuda", "int8_float16"), ("cpu", "int8")]


async def test_cpu_load_failure_is_e_stt_01() -> None:
    provider = FasterWhisperProvider(device="cpu", compute_type="int8")
    with patch(
        "app.services.providers.faster_whisper._load_whisper",
        side_effect=RuntimeError("model files missing"),
    ):
        with pytest.raises(ProviderError) as exc_info:
            provider._load_model()
    assert exc_info.value.code == "E-STT-01"


async def test_loaded_model_is_shared_between_providers() -> None:
    from app.services.providers import faster_whisper as fw

    built: list[str] = []

    class FakeWhisperModel:
        def __init__(self, model, device, compute_type, local_files_only):
            built.append(model)

    fake_module = SimpleNamespace(WhisperModel=FakeWhisperModel)
    fw._MODELS.clear()
    with patch.dict("sys.modules", {"faster_whisper": fake_module}):
        a = FasterWhisperProvider(model_size_or_path="tiny", device="cpu", compute_type="int8")
        b = FasterWhisperProvider(model_size_or_path="tiny", device="cpu", compute_type="int8")
        assert a._load_model() is b._load_model()
    assert built == ["tiny"]
    fw._MODELS.clear()


def test_local_jobs_are_not_resumable() -> None:
    assert FasterWhisperProvider.resumable is False


async def test_download_or_file_errors_do_not_fall_back_to_cpu() -> None:
    loads: list[str] = []

    def load(model, device, compute_type):
        loads.append(device)
        raise OSError(30, "Read-only file system: '/models/hub'")

    provider = FasterWhisperProvider(device="cuda", compute_type="int8_float16")
    with patch("app.services.providers.faster_whisper._load_whisper", side_effect=load):
        with pytest.raises(ProviderError) as exc_info:
            provider._load_model()
    assert exc_info.value.code == "E-STT-01"
    assert loads == ["cuda"]  # no pointless second download attempt on the CPU


def test_onnxruntime_telemetry_is_switched_off_before_loading() -> None:
    from app.services.providers import faster_whisper as fw

    calls: list[str] = []

    class FakeWhisperModel:
        def __init__(self, model, device, compute_type, local_files_only):
            calls.append("model")

    fw._MODELS.clear()
    with (
        patch("onnxruntime.disable_telemetry_events", side_effect=lambda: calls.append("off")),
        patch.dict(
            "sys.modules", {"faster_whisper": SimpleNamespace(WhisperModel=FakeWhisperModel)}
        ),
    ):
        fw._load_whisper("tiny", "cpu", "int8")
    fw._MODELS.clear()
    assert calls == ["off", "model"]


def test_onnxruntime_telemetry_variable_is_set_before_import(monkeypatch) -> None:
    from app.services.providers import faster_whisper as fw

    monkeypatch.delenv("ORT_DISABLE_TELEMETRY", raising=False)
    with patch("onnxruntime.disable_telemetry_events"):
        fw._no_onnx_telemetry()
    assert os.environ["ORT_DISABLE_TELEMETRY"] == "1"


def test_airgapped_load_uses_the_cache_only(monkeypatch) -> None:
    """AIRGAPPED=true: loading the speech model must not ask the Hugging Face Hub for updates."""
    import huggingface_hub.constants as hf_constants

    from app.services.providers import faster_whisper as fw

    seen: list[bool] = []

    class FakeWhisperModel:
        def __init__(self, model, device, compute_type, local_files_only):
            seen.append(local_files_only)

    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    fw._MODELS.clear()
    with patch.dict(
        "sys.modules", {"faster_whisper": SimpleNamespace(WhisperModel=FakeWhisperModel)}
    ):
        FasterWhisperProvider(
            model_size_or_path="tiny", device="cpu", compute_type="int8"
        )._load_model()
        fw._MODELS.clear()
        FasterWhisperProvider(
            model_size_or_path="tiny", device="cpu", compute_type="int8", offline=True
        )._load_model()
    fw._MODELS.clear()
    assert seen == [False, True]
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    monkeypatch.setattr(hf_constants, "HF_HUB_OFFLINE", False)
