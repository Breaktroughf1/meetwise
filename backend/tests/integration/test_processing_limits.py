"""BR-06: at most N meetings per user process at once; the rest wait (no failures)."""

import asyncio
import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import insert, select

from app.core.db import service_session
from app.models import Meeting
from app.services import processing

pytestmark = pytest.mark.asyncio


async def make_meeting(user_id: uuid.UUID) -> uuid.UUID:
    mid = uuid.uuid4()
    async with service_session() as s:
        await s.execute(
            insert(Meeting).values(
                id=mid,
                user_id=user_id,
                title="t",
                meeting_date=date.today(),
                source_type="pasted_text",
                status="uploaded",
                consent_confirmed_at=datetime.now(UTC),
            )
        )
    return mid


async def test_per_user_and_global_limits(two_users, monkeypatch) -> None:
    a, b = two_users
    running: dict[str, int] = {"a": 0, "b": 0, "total": 0}
    peak: dict[str, int] = {"a": 0, "b": 0, "total": 0}
    owner: dict[uuid.UUID, str] = {}

    async def slow_step(meeting_id: uuid.UUID) -> None:
        who = owner[meeting_id]
        running[who] += 1
        running["total"] += 1
        peak[who] = max(peak[who], running[who])
        peak["total"] = max(peak["total"], running["total"])
        await asyncio.sleep(0.05)
        running[who] -= 1
        running["total"] -= 1
        async with service_session() as s:
            m = (await s.execute(select(Meeting).where(Meeting.id == meeting_id))).scalar_one()
            m.status = "completed"

    settings = processing.get_settings()
    monkeypatch.setattr(settings, "max_processing_per_user", 2)
    monkeypatch.setattr(settings, "max_processing_total", 3)
    ids = []
    for user, label, n in ((a, "a", 5), (b, "b", 3)):
        for _ in range(n):
            mid = await make_meeting(user)
            owner[mid] = label
            ids.append(mid)
    await asyncio.gather(*[processing.process_meeting(m, analyze_step=slow_step) for m in ids])
    assert peak["a"] == 2 and peak["b"] <= 2 and peak["total"] == 3
    async with service_session() as s:
        statuses = set(
            (await s.execute(select(Meeting.status).where(Meeting.id.in_(ids)))).scalars()
        )
    assert statuses == {"completed"}  # queued meetings waited, none failed
