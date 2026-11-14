"""Transcription step (D-07) with the fake provider and in-memory storage."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import insert, select, text

from app.core.config import get_settings
from app.core.db import service_session
from app.models import Meeting
from app.services.processing import process_meeting
from app.services.providers.base import ProviderError, TranscriptionResult, Utterance
from app.services.providers.fake import FakeTranscriptionProvider
from app.services.storage import MemoryStorage

pytestmark = pytest.mark.asyncio


async def make_audio_meeting(
    user_id: uuid.UUID,
    storage: MemoryStorage,
    participants: list[str] | None = None,
    vocabulary: list[str] | None = None,
) -> uuid.UUID:
    mid = uuid.uuid4()
    path = f"{user_id}/{mid}/a.mp3"
    await storage.upload(path, b"ID3audio", "audio/mpeg")
    async with service_session() as s:
        await s.execute(
            insert(Meeting).values(
                id=mid,
                user_id=user_id,
                title="T",
                meeting_date=date(2026, 11, 14),
                source_type="audio",
                file_path=path,
                status="uploaded",
                consent_confirmed_at=datetime.now(UTC),
                participants=participants or [],
                vocabulary=vocabulary or [],
            )
        )
    return mid


async def meeting(mid: uuid.UUID) -> Meeting:
    async with service_session() as s:
        return (await s.execute(select(Meeting).where(Meeting.id == mid))).scalar_one()


async def no_analysis(_: uuid.UUID) -> None:
    return None


async def test_audio_is_transcribed_into_segments(two_users) -> None:
    a, _ = two_users
    storage = MemoryStorage()
    mid = await make_audio_meeting(a, storage)
    await process_meeting(
        mid, stt=FakeTranscriptionProvider(), storage=storage, analyze_step=no_analysis
    )
    m = await meeting(mid)
    assert m.status == "analyzing"
    assert m.stt_job_id == "fake-job"
    assert m.duration_seconds and m.duration_seconds > 0
    async with service_session() as s:
        rows = (
            await s.execute(
                text(
                    "select idx, speaker, start_ms from transcript_segments where meeting_id = :id"
                    " order by idx"
                ),
                {"id": mid},
            )
        ).all()
    assert len(rows) == 27
    assert rows[0].speaker == "Priya" and rows[0].start_ms == 0


async def test_silence_fails_with_stt03(two_users) -> None:  # TC-12 / BR-04
    a, _ = two_users
    storage = MemoryStorage()
    mid = await make_audio_meeting(a, storage)
    quiet = FakeTranscriptionProvider([Utterance(0, 500, "Speaker A", "um")])
    await process_meeting(mid, stt=quiet, storage=storage, analyze_step=no_analysis)
    m = await meeting(mid)
    assert (m.status, m.error_stage, m.error_code) == ("failed", "transcribing", "E-STT-03")


class FailingSTT:
    name = "failing"

    async def submit(self, audio: bytes, *, word_hints=None) -> str:
        raise ProviderError("E-STT-01", "HTTP 500")

    async def poll(self, job_id: str) -> TranscriptionResult | None:  # pragma: no cover
        return None


async def test_provider_failure_fails_with_stt01(two_users) -> None:  # TC-13
    a, _ = two_users
    storage = MemoryStorage()
    mid = await make_audio_meeting(a, storage)
    await process_meeting(mid, stt=FailingSTT(), storage=storage, analyze_step=no_analysis)
    m = await meeting(mid)
    assert (m.status, m.error_code) == ("failed", "E-STT-01")


async def test_too_long_recording_fails_with_upl03(two_users) -> None:  # DD-05
    a, _ = two_users
    storage = MemoryStorage()
    mid = await make_audio_meeting(a, storage)
    words = " ".join(["word"] * 30)
    over = (get_settings().max_audio_min + 1) * 60 * 1000
    long_audio = FakeTranscriptionProvider([Utterance(0, over, "Speaker A", words)])
    await process_meeting(mid, stt=long_audio, storage=storage, analyze_step=no_analysis)
    assert (await meeting(mid)).error_code == "E-UPL-03"


class RecordingSTT(FakeTranscriptionProvider):
    def __init__(self) -> None:
        super().__init__()
        self.hints: list[list[str] | None] = []

    async def submit(self, audio: bytes, *, word_hints=None) -> str:
        self.hints.append(word_hints)
        return await super().submit(audio, word_hints=word_hints)


async def test_participants_are_sent_as_word_hints(two_users) -> None:  # STT-05
    a, b = two_users
    storage = MemoryStorage()
    with_names = await make_audio_meeting(
        a, storage, participants=["Priya", "Ravi", "priya"], vocabulary=["Supabase", "ravi"]
    )
    without = await make_audio_meeting(b, storage)
    stt = RecordingSTT()
    await process_meeting(with_names, stt=stt, storage=storage, analyze_step=no_analysis)
    await process_meeting(without, stt=stt, storage=storage, analyze_step=no_analysis)
    assert stt.hints == [["Priya", "Ravi", "Supabase"], None]  # names first, then terms
