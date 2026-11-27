"""TEAM-01..04 workspaces: invitations, roles, workspace meetings, linked task owners, and
cross-workspace isolation (RLS + API)."""

import uuid
from datetime import date

import pytest
from sqlalchemy import text

from app.services.processing import process_meeting
from tests.integration.conftest import admin_session, create_user, delete_user, finish_jobs

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def three_users(two_users):
    a, b = two_users
    c = await create_user()
    yield a, b, c
    await delete_user(c)


def hdr(auth_header, uid):
    return auth_header(uid, email=f"{uid}@example.test")


async def make_workspace(api, h, name="Capstone team") -> str:
    res = await api.post("/api/workspaces", json={"name": name}, headers=h)
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def invite_and_join(api, ws, admin_h, uid, auth_header) -> None:
    inv = await api.post(
        f"/api/workspaces/{ws}/invites", json={"email": f"{uid}@example.test"}, headers=admin_h
    )
    assert inv.status_code == 201, inv.text
    res = await api.post(
        "/api/workspace-invites/accept",
        json={"token": inv.json()["token"]},
        headers=hdr(auth_header, uid),
    )
    assert res.status_code == 200 and res.json()["workspace_id"] == ws


async def workspace_meeting(api, h, ws: str | None) -> str:
    from app.services.providers.fake import DEMO_TRANSCRIPT

    data = {
        "title": "Team sync",
        "meeting_date": date.today().isoformat(),
        "source_type": "pasted_text",
        "consent": "true",
        "participants": ["Priya", "Ravi", "Anita"],
        "text": DEMO_TRANSCRIPT.read_text(),
    }
    if ws:
        data["workspace_id"] = ws
    res = await api.post("/api/meetings", data=data, headers=h)
    assert res.status_code == 201, res.text
    mid = res.json()["id"]
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    return mid


async def test_create_list_and_isolate_workspaces(api, three_users, auth_header) -> None:
    a, _b, c = three_users
    ha = hdr(auth_header, a)
    ws = await make_workspace(api, ha)
    lst = (await api.get("/api/workspaces", headers=ha)).json()
    assert [(w["id"], w["role"], w["members"]) for w in lst] == [(ws, "admin", 1)]
    detail = (await api.get(f"/api/workspaces/{ws}", headers=ha)).json()
    assert detail["members"][0]["is_you"] and detail["members"][0]["role"] == "admin"
    assert (await api.get(f"/api/workspaces/{ws}", headers=hdr(auth_header, c))).status_code == 404
    assert (await api.get("/api/workspaces", headers=hdr(auth_header, c))).json() == []
    assert (await api.post("/api/workspaces", json={"name": "  "}, headers=ha)).status_code == 422


async def test_invitations(api, three_users, auth_header) -> None:
    a, b, c = three_users
    ha, hb, hc = (hdr(auth_header, u) for u in (a, b, c))
    ws = await make_workspace(api, ha)
    inv = (
        await api.post(
            f"/api/workspaces/{ws}/invites", json={"email": f"{b}@EXAMPLE.test"}, headers=ha
        )
    ).json()
    assert inv["email"] == f"{b}@example.test" and len(inv["token"]) >= 40
    # Only the invited address can use it; every failure looks the same (404).
    assert (
        await api.post("/api/workspace-invites/accept", json={"token": inv["token"]}, headers=hc)
    ).status_code == 404
    ok = await api.post("/api/workspace-invites/accept", json={"token": inv["token"]}, headers=hb)
    assert ok.status_code == 200
    again = await api.post(
        "/api/workspace-invites/accept", json={"token": inv["token"]}, headers=hb
    )
    assert again.status_code == 404  # single use
    # Members cannot invite; non-members cannot see invites.
    assert (
        await api.post(
            f"/api/workspaces/{ws}/invites", json={"email": "x@example.test"}, headers=hb
        )
    ).status_code == 409
    assert (await api.get(f"/api/workspaces/{ws}", headers=hb)).json()["invites"] == []

    expired = (
        await api.post(
            f"/api/workspaces/{ws}/invites", json={"email": f"{c}@example.test"}, headers=ha
        )
    ).json()
    async with admin_session() as s:
        await s.execute(
            text(
                "update workspace_invites set expires_at = now() - interval '1 minute'"
                " where id = :i"
            ),
            {"i": expired["id"]},
        )
    assert (
        await api.post(
            "/api/workspace-invites/accept", json={"token": expired["token"]}, headers=hc
        )
    ).status_code == 404
    revoked = (
        await api.post(
            f"/api/workspaces/{ws}/invites", json={"email": f"{c}@example.test"}, headers=ha
        )
    ).json()
    assert (
        await api.delete(f"/api/workspaces/{ws}/invites/{revoked['id']}", headers=ha)
    ).status_code == 204
    assert (
        await api.post(
            "/api/workspace-invites/accept", json={"token": revoked["token"]}, headers=hc
        )
    ).status_code == 404
    assert (
        await api.post(f"/api/workspaces/{ws}/invites", json={"email": "not-an-email"}, headers=ha)
    ).status_code == 422
    async with admin_session() as s:
        stored = await s.scalar(
            text("select count(*) from workspace_invites where token_hash = :t"),
            {"t": inv["token"]},
        )
    assert stored == 0  # only the hash is stored


async def test_member_reads_owner_writes_admin_deletes(api, three_users, auth_header) -> None:
    a, b, c = three_users
    ha, hb, hc = (hdr(auth_header, u) for u in (a, b, c))
    ws = await make_workspace(api, ha)
    await invite_and_join(api, ws, ha, b, auth_header)
    mid = await workspace_meeting(api, ha, ws)

    detail = (await api.get(f"/api/meetings/{mid}", headers=hb)).json()
    assert detail["workspace_id"] == ws and detail["workspace_name"] == "Capstone team"
    assert detail["is_owner"] is False and detail["can_delete"] is False
    for path in ("", "/transcript", "/status", "/export?format=md"):
        assert (await api.get(f"/api/meetings/{mid}{path}", headers=hb)).status_code == 200, path
        assert (await api.get(f"/api/meetings/{mid}{path}", headers=hc)).status_code == 404, path
    assert mid in [m["id"] for m in (await api.get("/api/meetings", headers=hb)).json()["items"]]
    assert mid in [
        m["id"]
        for m in (await api.get("/api/meetings", params={"space": ws}, headers=hb)).json()["items"]
    ]
    assert (await api.get("/api/meetings", params={"space": "personal"}, headers=ha)).json()[
        "items"
    ] == []
    assert (await api.get("/api/meetings", headers=hc)).json()["items"] == []

    # Members cannot change the owner's meeting.
    for method, path, body in [
        ("PATCH", f"/api/meetings/{mid}/analysis", {"overview": "x"}),
        ("POST", f"/api/meetings/{mid}/regenerate", None),
        ("PATCH", f"/api/meetings/{mid}/transcript", {"segments": [{"idx": 0, "text": "x"}]}),
        ("PATCH", f"/api/meetings/{mid}", {"title": "x"}),
        ("POST", f"/api/meetings/{mid}/decisions", {"decision_text": "x"}),
    ]:
        res = await api.request(method, path, json=body, headers=hb)
        assert res.status_code == 404, (method, path)
    assert (await api.delete(f"/api/meetings/{mid}", headers=hb)).status_code == 409

    # A member's own workspace meeting can be deleted by the admin.
    theirs = await workspace_meeting(api, hb, ws)
    assert (await api.get(f"/api/meetings/{theirs}", headers=ha)).json()["can_delete"] is True
    assert (await api.delete(f"/api/meetings/{theirs}", headers=ha)).status_code == 204


async def test_move_personal_meeting_into_workspace_only(api, three_users, auth_header) -> None:
    a, _b, c = three_users
    ha, hc = hdr(auth_header, a), hdr(auth_header, c)
    ws = await make_workspace(api, ha)
    other = await make_workspace(api, hc, "Other team")
    mid = await workspace_meeting(api, ha, None)
    assert (
        await api.patch(f"/api/meetings/{mid}", json={"workspace_id": other}, headers=ha)
    ).status_code == 422
    moved = await api.patch(f"/api/meetings/{mid}", json={"workspace_id": ws}, headers=ha)
    assert moved.status_code == 200 and moved.json()["workspace_id"] == ws
    assert (
        await api.patch(f"/api/meetings/{mid}", json={"workspace_id": None}, headers=ha)
    ).status_code == 422
    assert (
        await api.patch(f"/api/meetings/{mid}", json={"workspace_id": ws}, headers=ha)
    ).status_code == 409
    bad = await api.post(
        "/api/meetings",
        data={
            "title": "x",
            "meeting_date": date.today().isoformat(),
            "source_type": "pasted_text",
            "consent": "true",
            "text": "Priya: hello. " * 30,
            "workspace_id": other,
        },
        headers=ha,
    )
    assert bad.status_code == 422  # cannot upload into someone else's workspace


async def test_link_task_owner_to_member(api, three_users, auth_header) -> None:  # TEAM-04
    a, b, c = three_users
    ha, hb, hc = (hdr(auth_header, u) for u in (a, b, c))
    ws = await make_workspace(api, ha)
    await invite_and_join(api, ws, ha, b, auth_header)
    mid = await workspace_meeting(api, ha, ws)
    task = (await api.get(f"/api/meetings/{mid}", headers=ha)).json()["action_items"][0]
    url = f"/api/meetings/{mid}/action-items/{task['id']}"

    assert (await api.patch(url, json={"owner_user_id": str(c)}, headers=ha)).status_code == 422
    linked = await api.patch(url, json={"owner_user_id": str(b)}, headers=ha)
    assert linked.status_code == 200 and linked.json()["owner_user_id"] == str(b)

    mine = (await api.get("/api/action-items", params={"status": "all"}, headers=hb)).json()[
        "items"
    ]
    assert [t["id"] for t in mine] == [task["id"]]
    assert (await api.get("/api/dashboard", headers=hb)).json()["open_tasks"] == 1
    done = await api.patch(url, json={"status": "completed"}, headers=hb)
    assert done.status_code == 200 and done.json()["status"] == "completed"
    assert (await api.patch(url, json={"task_text": "changed"}, headers=hb)).status_code == 409
    assert (await api.patch(url, json={"status": "pending"}, headers=hc)).status_code == 404

    # Personal meetings cannot link owners to members.
    personal = await workspace_meeting(api, ha, None)
    pt = (await api.get(f"/api/meetings/{personal}", headers=ha)).json()["action_items"][0]
    r = await api.patch(
        f"/api/meetings/{personal}/action-items/{pt['id']}",
        json={"owner_user_id": str(b)},
        headers=ha,
    )
    assert r.status_code == 422


async def test_leave_and_remove_members(api, three_users, auth_header) -> None:
    a, b, _c = three_users
    ha, hb = hdr(auth_header, a), hdr(auth_header, b)
    ws = await make_workspace(api, ha)
    await invite_and_join(api, ws, ha, b, auth_header)
    mid = await workspace_meeting(api, ha, ws)
    assert (
        await api.delete(f"/api/workspaces/{ws}/members/{a}", headers=ha)
    ).status_code == 409  # last admin
    assert (
        await api.delete(f"/api/workspaces/{ws}/members/{a}", headers=hb)
    ).status_code == 409  # not admin
    assert (
        await api.delete(f"/api/workspaces/{ws}/members/{b}", headers=hb)
    ).status_code == 204  # leaves
    assert (await api.get(f"/api/meetings/{mid}", headers=hb)).status_code == 404
    assert (await api.get(f"/api/workspaces/{ws}", headers=hb)).status_code == 404
