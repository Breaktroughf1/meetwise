"""DB-backed audit fixes: file_path constraint (SA-01), rate limit (SA-03), stale sweep (SA-07)."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import insert, text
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


async def test_signup_trigger_caps_profile_text() -> None:
    """S-01: a sign-up through the Auth API directly cannot store an over-long name or notice
    version; a blank name becomes null; the table refuses longer values from any other path."""
    import json

    from sqlalchemy.exc import DBAPIError

    from tests.integration.conftest import admin_session, delete_user

    cases = {"x" * 500: "x" * 80, "  Priya Raman  ": "Priya Raman", "   ": None}
    for raw, expected in cases.items():
        uid = uuid.uuid4()
        meta = {"adult_confirmed": True, "privacy_notice_version": "v" * 100, "display_name": raw}
        async with admin_session() as s:
            await s.execute(
                text(
                    "insert into auth.users (id, instance_id, aud, role, email,"
                    " raw_user_meta_data, created_at, updated_at) values (:id,"
                    " '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',"
                    " :email, cast(:meta as jsonb), now(), now())"
                ),
                {"id": uid, "email": f"{uid}@example.test", "meta": json.dumps(meta)},
            )
        try:
            async with admin_session() as s:
                name, notice = (
                    await s.execute(
                        text(
                            "select display_name, privacy_notice_version from public.profiles"
                            " where id = :id"
                        ),
                        {"id": uid},
                    )
                ).one()
                assert name == expected
                assert notice == "v" * 32
            with pytest.raises(DBAPIError):
                async with admin_session() as s:
                    await s.execute(
                        text("update public.profiles set display_name = :n where id = :id"),
                        {"n": "y" * 81, "id": uid},
                    )
        finally:
            await delete_user(uid)
