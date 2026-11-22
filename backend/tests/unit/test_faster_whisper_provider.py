"""Tests for FasterWhisper local speech-to-text provider (offline air-gapped transcription)."""

import asyncio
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
        assert "Could not load local faster-whisper model" in str(exc_info.value)


async def test_faster_whisper_poll_unknown_job() -> None:
    provider = FasterWhisperProvider()
    with pytest.raises(ProviderError) as exc_info:
        await provider.poll("unknown-job-id")
    assert exc_info.value.code == "E-STT-01"
