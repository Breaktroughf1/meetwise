"""Meetings API (docs/08 §4). Demo: multipart create for audio, TXT and pasted text (DD-02)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from sqlalchemy import insert, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import get_user_session
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.models import Meeting, TranscriptSegment
from app.schemas.meetings import MeetingCreated
from app.services.file_validation import (
    MB,
    TRANSCRIPT_MAX_MB,
    validate_audio,
    validate_text,
    validate_transcript_file,
)
from app.services.processing import process_meeting
from app.services.storage import Storage, get_storage
from app.services.transcript_text import parse_transcript_text

router = APIRouter(prefix="/meetings", tags=["meetings"])
IST = ZoneInfo("Asia/Kolkata")
AUDIO_CONTENT_TYPE = {"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4"}


def today_ist() -> date:
    return datetime.now(IST).date()


def _clean_participants(raw: list[str]) -> list[str]:
    names = [p.strip() for p in raw if p.strip()]
    if len(names) > 20 or any(len(n) > 60 for n in names):
        raise AppError("E-GEN-03", 422, fields=["participants"])
    return list(dict.fromkeys(names))


async def _read_limited(upload: UploadFile, limit_bytes: int) -> bytes:
    data = await upload.read(limit_bytes + 1)  # never read more than limit + 1 into memory
    await upload.close()
    return data


@router.post("", status_code=201, response_model=MeetingCreated)
async def create_meeting(
    background: BackgroundTasks,
    title: Annotated[str, Form(min_length=1, max_length=120)],
    meeting_date: Annotated[date, Form()],
    source_type: Annotated[Literal["audio", "transcript_file", "pasted_text"], Form()],
    consent: Annotated[bool, Form()] = False,
    participants: Annotated[list[str] | None, Form()] = None,
    text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> MeetingCreated:
    title = title.strip()
    if not title:
        raise AppError("E-GEN-03", 422, fields=["title"])
    if not consent:  # BR-05 / ING-06 / TC-09
        raise AppError("E-GEN-03", 422, fields=["consent"])
    if meeting_date > today_ist() + timedelta(days=1):  # BR-07
        raise AppError("E-GEN-03", 422, fields=["meeting_date"])
    names = _clean_participants(participants or [])

    meeting_id = uuid.uuid4()
    row: dict[str, object] = {
        "id": meeting_id,
        "user_id": user.id,
        "title": title,
        "meeting_date": meeting_date,
        "participants": names,
        "source_type": source_type,
        "consent_confirmed_at": datetime.now(UTC),
    }
    audio: tuple[str, bytes, str] | None = None
    transcript: str | None = None

    if source_type == "audio":
        if file is None or not file.filename:
            raise AppError("E-GEN-03", 422, fields=["file"])
        data = await _read_limited(file, settings.max_upload_mb * MB)
        ext = validate_audio(file.filename, file.content_type, data, max_mb=settings.max_upload_mb)
        path = f"{user.id}/{meeting_id}/{uuid.uuid4()}.{ext}"  # BR-03
        row |= {
            "file_path": path,
            "original_filename": file.filename[:255],
            "file_size_bytes": len(data),
            "status": "draft",
        }
        audio = (path, data, AUDIO_CONTENT_TYPE[ext])
    elif source_type == "transcript_file":
        if file is None or not file.filename:
            raise AppError("E-GEN-03", 422, fields=["file"])
        data = await _read_limited(file, TRANSCRIPT_MAX_MB * MB)
        transcript = validate_transcript_file(
            file.filename, file.content_type, data, settings.max_transcript_chars
        )
        row |= {"original_filename": file.filename[:255], "file_size_bytes": len(data)}
    else:
        transcript = validate_text(text or "", max_chars=settings.max_transcript_chars)

    await session.execute(insert(Meeting).values(**row))
    if transcript is not None:
        segments = parse_transcript_text(transcript)
        if not segments:
            raise AppError("E-UPL-04", 400)
        await session.execute(
            insert(TranscriptSegment),
            [
                {
                    "meeting_id": meeting_id,
                    "idx": s.idx,
                    "start_ms": s.start_ms,
                    "end_ms": s.end_ms,
                    "speaker": s.speaker,
                    "text": s.text,
                    "original_text": s.text,
                }
                for s in segments
            ],
        )
    elif audio is not None:
        path, data, content_type = audio
        await storage.upload(path, data, content_type)  # failure rolls back the row

    status = "uploaded"
    await session.execute(update(Meeting).where(Meeting.id == meeting_id).values(status=status))
    await session.commit()  # the background task must see the committed row
    background.add_task(process_meeting, meeting_id)
    return MeetingCreated(id=meeting_id, status=status)
