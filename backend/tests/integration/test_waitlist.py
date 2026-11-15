"""ENG-05 pricing waitlist."""

import pytest
from sqlalchemy import text

from tests.integration.conftest import admin_session

pytestmark = pytest.mark.asyncio


async def test_join_change_and_leave_the_waitlist(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    assert (await api.get("/api/waitlist", headers=h)).json() is None

    res = await api.put(
        "/api/waitlist", json={"plan": "student", "note": "  for my   team "}, headers=h
    )
    assert res.status_code == 200, res.text
    assert res.json()["plan"] == "student" and res.json()["note"] == "for my team"
    res = await api.put("/api/waitlist", json={"plan": "pro", "billing": "yearly"}, headers=h)
    assert (res.json()["plan"], res.json()["billing"], res.json()["note"]) == (
        "pro",
        "yearly",
        None,
    )
    assert (await api.get("/api/waitlist", headers=h)).json()["plan"] == "pro"

    # One row per user; the other user sees only their own (none).
    assert (await api.get("/api/waitlist", headers=auth_header(b))).json() is None
    async with admin_session() as s:
        assert (
            await s.scalar(text("select count(*) from waitlist where user_id = :u"), {"u": a}) == 1
        )
        props = (
            await s.execute(
                text(
                    "select props from analytics_events where event = 'waitlist_joined'"
                    " order by id desc limit 1"
                )
            )
        ).scalar_one()
    assert props == {"plan": "pro", "billing": "yearly"}  # never the note

    exported = (await api.get("/api/me/export", headers=h)).json()
    assert exported["waitlist"]["plan"] == "pro"

    assert (await api.delete("/api/waitlist", headers=h)).status_code == 204
    assert (await api.get("/api/waitlist", headers=h)).json() is None


async def test_waitlist_validation_and_sign_in(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    assert (await api.put("/api/waitlist", json={"plan": "free"}, headers=h)).status_code == 422
    assert (
        await api.put("/api/waitlist", json={"plan": "pro", "note": "x" * 501}, headers=h)
    ).status_code == 422
    assert (await api.put("/api/waitlist", json={"plan": "pro"})).status_code == 401
