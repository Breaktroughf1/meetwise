"""ENG-04 sample meeting."""

import asyncio

import pytest
from sqlalchemy import text

from tests.integration.conftest import admin_session

pytestmark = pytest.mark.asyncio


async def test_sample_meeting_created_once_with_checked_notes(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    first = await api.post("/api/me/sample-meeting", headers=h)
    assert first.status_code == 200, first.text
    mid = first.json()["id"]
    assert (await api.post("/api/me/sample-meeting", headers=h)).json()["id"] == mid

    detail = (await api.get(f"/api/meetings/{mid}", headers=h)).json()
    assert detail["is_sample"] is True
    assert detail["status"] == "completed"
    assert detail["title"].startswith("Sample: ")
    assert detail["analysis"]["overview"]
    assert detail["decisions"] and detail["action_items"]
    # Faithfulness rules apply as for any meeting: unknown owners stay empty and are flagged.
    unowned = [i for i in detail["action_items"] if i["owner"] is None]
    assert unowned and all(i["needs_review"] for i in unowned)

    listed = (await api.get("/api/meetings", headers=h)).json()["items"]
    assert [(i["id"], i["is_sample"]) for i in listed] == [(mid, True)]
    # Another user can't see it, and gets their own.
    assert (await api.get(f"/api/meetings/{mid}", headers=auth_header(b))).status_code == 404
    assert (await api.post("/api/me/sample-meeting", headers=auth_header(b))).json()["id"] != mid

    # Tasks in the sample (overdue by date) never trigger reminders.
    async with admin_session() as s:
        recipients = (
            (
                await s.execute(
                    text("select user_id from public.reminder_recipients(current_date + 365)")
                )
            )
            .scalars()
            .all()
        )
    assert a not in recipients

    # It's an ordinary meeting: the user can delete it, and then create it again.
    assert (await api.delete(f"/api/meetings/{mid}", headers=h)).status_code == 204
    again = (await api.post("/api/me/sample-meeting", headers=h)).json()["id"]
    assert again != mid


async def test_parallel_requests_create_one_sample(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    results = await asyncio.gather(
        *(api.post("/api/me/sample-meeting", headers=h) for _ in range(3))
    )
    assert all(r.status_code == 200 for r in results)
    assert len({r.json()["id"] for r in results}) == 1
