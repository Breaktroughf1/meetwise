"""DD-02: remove direct uploads that were started but never finalised.

A draft holds a one-time upload URL valid for 2 hours. After DRAFT_TTL nothing can still be
uploaded to it, so the draft row and any object that did arrive (never checked, never processed)
are deleted. Runs in the worker as the service role; paths are re-checked with owned_path.
"""

import contextlib
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from app.core.db import service_session
from app.models import Meeting
from app.services.storage import UPLOAD_URL_TTL_S, Storage, StorageError, owned_path

DRAFT_TTL = timedelta(seconds=UPLOAD_URL_TTL_S) + timedelta(hours=1)
log = logging.getLogger("meetwise.drafts")


async def purge_stale_drafts(storage: Storage, *, now: datetime | None = None) -> int:
    cutoff = (now or datetime.now(UTC)) - DRAFT_TTL
    async with service_session() as s:
        rows = (
            await s.execute(
                select(Meeting.id, Meeting.user_id, Meeting.file_path).where(
                    Meeting.status == "draft", Meeting.created_at < cutoff
                )
            )
        ).all()
    if not rows:
        return 0
    paths = []
    for meeting_id, user_id, file_path in rows:
        with contextlib.suppress(StorageError):  # a path outside the owner's folder is skipped
            if path := owned_path(user_id, meeting_id, file_path):
                paths.append(path)
    with contextlib.suppress(StorageError):
        await storage.delete(paths)
    async with service_session() as s:
        await s.execute(
            delete(Meeting).where(Meeting.id.in_([r[0] for r in rows]), Meeting.status == "draft")
        )
    log.info("stale drafts removed", extra={"stage": "drafts", "status_code": len(rows)})
    return len(rows)
