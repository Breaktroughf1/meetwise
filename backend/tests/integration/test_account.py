"""AUTH-05 account deletion and profile."""

import uuid
from datetime import date

import pytest
from sqlalchemy import text

from app.services.processing import process_meeting
from tests.integration.conftest import admin_session

pytestmark = pytest.mark.asyncio
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 200


async def count(sql: str, **params) -> int:
    async with admin_session() as s:
        return (await s.execute(text(sql), params)).scalar_one()


async def test_profile_read_and_update(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a, email="priya@example.test")
    me = (await api.get("/api/me", headers=h)).json()
    assert me["id"] == str(a) and me["email"] == "priya@example.test" and me["meetings"] == 0
    res = await api.patch("/api/me", headers=h, json={"display_name": "  Priya   S  "})
    assert res.json()["display_name"] == "Priya S"
    assert (
        await api.patch("/api/me", headers=h, json={"display_name": "x" * 81})
    ).status_code == 422


async def test_delete_account_removes_everything(api, storage, two_users, auth_header) -> None:
    a, b = two_users
    ha, hb = auth_header(a), auth_header(b)
    form = {
        "title": "t",
        "meeting_date": date.today().isoformat(),
        "source_type": "audio",
        "consent": "true",
    }
    mid = (
        await api.post(
            "/api/meetings", headers=ha, data=form, files={"file": ("a.mp3", MP3, "audio/mpeg")}
        )
    ).json()["id"]
    await process_meeting(uuid.UUID(mid), storage=storage)
    other = (
        await api.post(
            "/api/meetings", headers=hb, data=form, files={"file": ("b.mp3", MP3, "audio/mpeg")}
        )
    ).json()["id"]
    assert len(storage.objects) == 2

    # The local storage fake has no storage.objects table rows; mirror A's object there so the
    # folder sweep (which reads storage.objects) finds it, as it would in the real stack.
    a_path = next(p for p in storage.objects if p.startswith(f"{a}/"))
    async with admin_session() as s:
        await s.execute(
            text("insert into storage.objects (bucket_id, name) values ('meeting-audio', :n)"),
            {"n": a_path},
        )

    assert (
        await api.request("DELETE", "/api/me", headers=ha, json={"confirm": "delete"})
    ).status_code == 422
    res = await api.request("DELETE", "/api/me", headers=ha, json={"confirm": "DELETE"})
    assert res.status_code == 204

    assert a_path not in storage.objects and any(p.startswith(f"{b}/") for p in storage.objects)
    assert await count("select count(*) from auth.users where id = :u", u=a) == 0
    assert await count("select count(*) from profiles where id = :u", u=a) == 0
    for table in ("meetings", "transcript_segments", "analyses", "decisions", "action_items"):
        q = f"select count(*) from {table} t"  # noqa: S608
        q += " where t.user_id = :u" if table == "meetings" else " where t.meeting_id = :m"
        assert await count(q, u=a, m=mid) == 0, table
    assert await count("select count(*) from rate_limit_hits where key like :k", k=f"%:{a}") == 0
    assert await count("select count(*) from deletion_log where user_id = :u", u=a) >= 2

    # The still-unexpired token no longer works anywhere.
    assert (await api.get("/api/meetings", headers=ha)).status_code == 401
    assert (await api.get("/api/me", headers=ha)).status_code == 401
    # User B is untouched.
    assert (await api.get(f"/api/meetings/{other}", headers=hb)).status_code == 200
