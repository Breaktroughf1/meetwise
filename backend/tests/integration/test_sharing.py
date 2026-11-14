"""EXP-04 share links, ENG-02 feedback, ENG-03 analytics without content."""

import uuid

import pytest
from sqlalchemy import text

from app.services.analytics import clean_props, user_hash
from app.services.processing import process_meeting
from tests.integration.conftest import admin_session, finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def processed(api, h) -> str:
    mid = await create(api, h)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    return mid


async def test_share_link_lifecycle(api, two_users, auth_header) -> None:
    a, b = two_users
    ha, hb = auth_header(a), auth_header(b)
    mid = await processed(api, ha)
    assert (
        await api.post(f"/api/meetings/{mid}/share-links", json={"days": 2}, headers=ha)
    ).status_code == 422
    assert (
        await api.post(f"/api/meetings/{mid}/share-links", json={"days": 7}, headers=hb)
    ).status_code == 404
    created = await api.post(f"/api/meetings/{mid}/share-links", json={"days": 7}, headers=ha)
    assert created.status_code == 201
    link = created.json()

    public = await api.get(f"/api/shared/{link['token']}")  # no Authorization header
    assert public.status_code == 200
    assert (
        public.headers["cache-control"] == "no-store"
        and "noindex" in public.headers["x-robots-tag"]
    )
    notes = public.json()
    assert notes["title"] == "Capstone sprint planning" and notes["overview"]
    assert len(notes["action_items"]) == 4 and len(notes["decisions"]) == 4
    for leaked in ("evidence", "transcript", "segments", "participants", "file_path", "user_id"):
        assert leaked not in str(notes.keys()) and leaked not in str(
            notes["action_items"][0].keys()
        )

    listed = (await api.get(f"/api/meetings/{mid}/share-links", headers=ha)).json()
    assert [x["id"] for x in listed] == [link["id"]] and "token" not in listed[0]
    async with admin_session() as s:
        assert (
            await s.scalar(
                text("select count(*) from share_links where token_hash = :t"), {"t": link["token"]}
            )
            == 0
        )

    assert (
        await api.delete(f"/api/meetings/{mid}/share-links/{link['id']}", headers=ha)
    ).status_code == 204
    assert (await api.get(f"/api/shared/{link['token']}")).status_code == 404
    assert (await api.get("/api/shared/not-a-real-token-at-all-xxxxx")).status_code == 404

    expiring = (
        await api.post(f"/api/meetings/{mid}/share-links", json={"days": 1}, headers=ha)
    ).json()
    async with admin_session() as s:
        await s.execute(
            text("update share_links set expires_at = now() - interval '1 second' where id = :i"),
            {"i": expiring["id"]},
        )
    assert (await api.get(f"/api/shared/{expiring['token']}")).status_code == 404


async def test_feedback_one_per_user_and_visible_meetings_only(api, two_users, auth_header) -> None:
    a, b = two_users
    ha, hb = auth_header(a), auth_header(b)
    mid = await processed(api, ha)
    assert (await api.get(f"/api/meetings/{mid}/feedback", headers=ha)).json() is None
    r = await api.put(
        f"/api/meetings/{mid}/feedback",
        json={"rating": "down", "comment": "  missed   a task "},
        headers=ha,
    )
    assert r.status_code == 200 and r.json() == {"rating": "down", "comment": "missed a task"}
    await api.put(f"/api/meetings/{mid}/feedback", json={"rating": "up"}, headers=ha)
    assert (await api.get(f"/api/meetings/{mid}/feedback", headers=ha)).json() == {
        "rating": "up",
        "comment": None,
    }
    assert (
        await api.put(f"/api/meetings/{mid}/feedback", json={"rating": "up"}, headers=hb)
    ).status_code == 404
    async with admin_session() as s:
        assert (
            await s.scalar(text("select count(*) from feedback where meeting_id = :m"), {"m": mid})
            == 1
        )


async def test_analytics_events_carry_no_content(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await processed(api, h)
    await api.get(f"/api/meetings/{mid}", headers=h)
    await api.get(f"/api/meetings/{mid}/export?format=md", headers=h)
    async with admin_session() as s:
        rows = (
            await s.execute(
                text(
                    "select event, user_hash, props::text from analytics_events"
                    " where user_hash = :u"
                ),
                {"u": user_hash(a)},
            )
        ).all()
    events = {r.event for r in rows}
    assert {"meeting_created", "notes_viewed", "export"} <= events
    blob = " ".join(f"{r.user_hash} {r.props}" for r in rows)
    for secret in (str(a), "Capstone", "Supabase", "Priya", "@example"):
        assert secret not in blob
    assert clean_props("export", {"format": "pdf", "title": "Secret plan"}) == {"format": "pdf"}
    assert clean_props("unknown_event", {"x": 1}) == {}
