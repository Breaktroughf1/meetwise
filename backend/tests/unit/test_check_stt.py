"""./meetwise check-stt reports transcription results without logging content."""

import pytest

from app.services.providers.base import TranscriptionResult, Utterance
from scripts import check_stt

pytestmark = pytest.mark.asyncio


async def test_offline_provider_passes_and_summarises(capsys) -> None:
    assert await check_stt.check(b"ID3fake-audio", show_text=False) == 0
    out = capsys.readouterr().out
    assert "STT provider: fake" in out and "PASS  transcript" in out and "speakers" in out


async def test_empty_input_explains_usage(capsys) -> None:
    assert await check_stt.check(b"", show_text=False) == 1
    assert "usage: ./meetwise check-stt" in capsys.readouterr().out


def test_summary_counts_speakers_and_words() -> None:
    result = TranscriptionResult(
        utterances=[Utterance(0, 1, "A", "hello there"), Utterance(1, 2, "B", "hi")],
        duration_seconds=12,
    )
    assert check_stt.summary(result) == "2 utterances, 2 speakers (A, B), 3 words, duration 12s"
