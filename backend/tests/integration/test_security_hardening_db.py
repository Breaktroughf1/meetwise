"""DB-backed audit fixes: file_path constraint (SA-01), rate limit (SA-03), stale sweep (SA-07)."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import insert, text, update
from sqlalchemy.exc import IntegrityError

from app.core.db import service_session
from app.models import Meeting

pytestmark = pytest.mark.asyncio


async def test_db_rejects_file_path_outside_owner_folder(two_users) -> None:
    a, b = two_users
    mid = uuid.uuid4()
    with pytest.raises(IntegrityError):
        async with service_session() as s:
            await s.execute(
                insert(Meeting).values(
                    id=mid,
                    user_id=b,
                    title="t",
                    meeting_date=date.today(),
                    source_type="audio",
                    file_path=f"{a}/{uuid.uuid4()}/victim.mp3",
                    consent_confirmed_at=datetime.now(UTC),
                )
            )


async def test_create_meeting_is_rate_limited(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    data = {
        "title": "t",
        "meeting_date": date.today().isoformat(),
        "source_type": "pasted_text",
        "consent": "true",
        "text": "Priya: hello",
    }
    for _ in range(20):
        assert (await api.post("/api/meetings", data=data, headers=h)).status_code == 201
    res = await api.post("/api/meetings", data=data, headers=h)
    assert res.status_code == 429
    assert res.json()["error"]["code"] == "E-GEN-05"
    assert int(res.headers["Retry-After"]) > 0


async def test_stuck_meeting_becomes_retryable(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    data = {
        "title": "t",
        "meeting_date": date.today().isoformat(),
        "source_type": "pasted_text",
        "consent": "true",
        "text": "Priya: hello",
    }
    mid = (await api.post("/api/meetings", data=data, headers=h)).json()["id"]
    async with service_session() as s:  # simulate a task lost to a restart 40 minutes ago
        await s.execute(text("alter table meetings disable trigger meetings_updated_at"))
        await s.execute(
            update(Meeting)
            .where(Meeting.id == uuid.UUID(mid))
            .values(status="analyzing", updated_at=datetime.now(UTC) - timedelta(minutes=40))
        )
        await s.execute(text("alter table meetings enable trigger meetings_updated_at"))
    status = (await api.get(f"/api/meetings/{mid}/status", headers=h)).json()
    assert (status["status"], status["error_code"]) == ("failed", "E-AI-01")
    assert (await api.post(f"/api/meetings/{mid}/retry", headers=h)).status_code == 202


async def test_recent_running_meeting_is_left_alone(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    data = {
        "title": "t",
        "meeting_date": date.today().isoformat(),
        "source_type": "pasted_text",
        "consent": "true",
        "text": "Priya: hello",
    }
    mid = (await api.post("/api/meetings", data=data, headers=h)).json()["id"]
    assert (await api.get(f"/api/meetings/{mid}/status", headers=h)).json()["status"] == "uploaded"
