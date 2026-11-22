"""OPS-02 / BR-18: per-user monthly audio-minute cap, checked before processing starts.

Usage = the duration of the user's audio meetings created this calendar month (IST), drafts
excluded. A meeting counts once, however often it is retried or regenerated.
"""

import uuid
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import Meeting

IST = ZoneInfo("Asia/Kolkata")


def month_window(today: date) -> tuple[datetime, date]:
    """Start of this month (as a UTC instant) and the first day of next month (the reset date)."""
    start = date(today.year, today.month, 1)
    reset = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
    return datetime.combine(start, time(), IST).astimezone(UTC), reset


async def audio_seconds_used(session: AsyncSession, user_id: uuid.UUID, since: datetime) -> int:
    used = await session.scalar(
        select(func.coalesce(func.sum(Meeting.duration_seconds), 0)).where(
            Meeting.user_id == user_id,
            Meeting.source_type.in_(("audio", "video")),
            Meeting.status != "draft",
            Meeting.created_at >= since,
        )
    )
    return int(used or 0)


async def check_audio_cap(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    cap_minutes: int,
    today: date,
    new_seconds: int = 0,
) -> None:
    """Raise E-UPL-05 (429) when the new recording would exceed this month's cap. With
    new_seconds=0 (duration not known yet) it refuses only when the cap is already used up."""
    if cap_minutes <= 0:
        return
    since, reset = month_window(today)
    used = await audio_seconds_used(session, user_id, since)
    over = used + new_seconds > cap_minutes * 60 if new_seconds else used >= cap_minutes * 60
    if over:
        raise AppError("E-UPL-05", 429, reset=reset.strftime("%-d %B %Y"))
