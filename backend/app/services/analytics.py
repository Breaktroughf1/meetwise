"""Privacy-friendly product analytics (ENG-03, PRD §6).

Events carry no content: no transcript, notes, titles, names or emails. The user is a salted
SHA-256 hash (ANALYTICS_SALT), never the id, and only the properties listed below are kept,
coerced to short scalars. Tracking is best effort: it never fails or slows down a request
noticeably. Events older than RETENTION_DAYS are deleted by the worker.
"""

import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import service_session

log = logging.getLogger("meetwise.analytics")
RETENTION_DAYS = 180

ALLOWED: dict[str, set[str]] = {
    "signed_up": {"provider"},
    "meeting_created": {"source_type", "duration_bucket"},
    "processing_completed": {"duration_s", "model", "chunks"},
    "processing_failed": {"stage", "error_code"},
    "notes_viewed": set(),
    "item_confirmed": {"kind"},
    "item_edited": {"field"},
    "item_deleted": {"kind"},
    "export": {"format"},
    "share_link_created": {"days"},
    "feedback": {"rating"},
    "waitlist_joined": {"plan", "billing"},
}


def user_hash(user_id: uuid.UUID | str) -> str:
    salt = get_settings().analytics_salt.get_secret_value() or "meetwise-dev-salt"
    return hashlib.sha256(f"{salt}:{user_id}".encode()).hexdigest()


def duration_bucket(seconds: int | None) -> str:
    if seconds is None:
        return "unknown"
    minutes = seconds / 60
    return (
        "<10m"
        if minutes < 10
        else "10-30m"
        if minutes < 30
        else "30-60m"
        if minutes <= 60
        else ">60m"
    )


def clean_props(event: str, props: dict[str, object]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key in ALLOWED.get(event, set()):
        value = props.get(key)
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, int | float):
            out[key] = value
        else:
            out[key] = str(value)[:40]
    return out


async def track(event: str, user_id: uuid.UUID | str | None = None, **props: object) -> None:
    if event not in ALLOWED:
        return
    try:
        async with service_session() as s:
            await s.execute(
                text(
                    "insert into public.analytics_events (event, user_hash, props)"
                    " values (:e, :u, cast(:p as jsonb))"
                ),
                {
                    "e": event,
                    "u": user_hash(user_id) if user_id else None,
                    "p": json.dumps(clean_props(event, props)),
                },
            )
    except Exception as exc:  # analytics must never break the product
        log.warning("analytics event dropped", extra={"error_type": type(exc).__name__})


async def purge_old_events(now: datetime | None = None) -> None:
    cutoff = (now or datetime.now(UTC)) - timedelta(days=RETENTION_DAYS)
    async with service_session() as s:
        await s.execute(
            text("delete from public.analytics_events where created_at < :c"), {"c": cutoff}
        )
