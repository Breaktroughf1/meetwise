"""PRV-01 / BR-17: delete audio once processed_at + the owner's retention period has passed.

Runs in the worker as the service role (hourly; the setting is in days). Only the audio file is
deleted: the transcript and notes remain. "Keep" (-1) is never purged. Paths are re-checked with
owned_path. If the storage delete fails, the rows are left unchanged and retried next time.
"""

import contextlib
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import text, update

from app.core.db import service_session
from app.models import Meeting
from app.services.storage import Storage, StorageError, owned_path

log = logging.getLogger("meetwise.retention")
BATCH = 200

DUE_SQL = text(
    """
    select m.id, m.user_id, m.file_path
      from public.meetings m
      join public.profiles p on p.id = m.user_id
     where m.file_path is not null
       and m.audio_deleted_at is null
       and m.processed_at is not null
       and m.status in ('completed', 'failed')
       and p.audio_retention_days > 0
       and m.processed_at + make_interval(days => p.audio_retention_days) < :now
     order by m.processed_at
     limit :batch
    """
)


async def purge_expired_audio(storage: Storage, *, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    async with service_session() as s:
        rows = (await s.execute(DUE_SQL, {"now": now, "batch": BATCH})).all()
    if not rows:
        return 0
    paths: list[str] = []
    ids: list[uuid.UUID] = []
    for meeting_id, user_id, file_path in rows:
        with contextlib.suppress(StorageError):  # a path outside the owner's folder is skipped
            if path := owned_path(user_id, meeting_id, file_path):
                paths.append(path)
                ids.append(meeting_id)
    if not ids:
        return 0
    try:
        await storage.delete(paths)
    except StorageError:
        log.error("retention delete failed", extra={"stage": "retention"})
        return 0
    async with service_session() as s:
        await s.execute(
            update(Meeting)
            .where(Meeting.id.in_(ids), Meeting.audio_deleted_at.is_(None))
            .values(file_path=None, audio_deleted_at=now)
        )
    log.info("expired audio deleted", extra={"stage": "retention", "status_code": len(ids)})
    return len(ids)
