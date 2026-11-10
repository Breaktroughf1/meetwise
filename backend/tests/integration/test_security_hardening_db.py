"""DB-backed audit fixes: file_path constraint (SA-01), rate limit (SA-03), stale sweep (SA-07)."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import insert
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
