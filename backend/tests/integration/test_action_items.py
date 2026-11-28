"""Action item and decision editing (D-12): S-06 rules, persistence and cross-user 404s."""

import uuid
from datetime import date

import pytest

from app.services.processing import process_meeting
from app.services.providers.fake import DEMO_TRANSCRIPT

pytestmark = pytest.mark.asyncio


async def completed_meeting(api, headers, participants=("Priya", "Ravi", "Anita")) -> dict:
    res = await api.post(
        "/api/meetings",
        headers=headers,
        data={
            "title": "Capstone sprint planning",
            "meeting_date": date.today().isoformat(),
            "source_type": "pasted_text",
            "consent": "true",
            "participants": list(participants),
            "text": DEMO_TRANSCRIPT.read_text(),
        },
    )
    mid = res.json()["id"]
    await process_meeting(uuid.UUID(mid))
    return (await api.get(f"/api/meetings/{mid}", headers=headers)).json()


async def test_edit_slides_task_like_the_demo_and_it_persists(api, two_users, auth_header):
    a, _ = two_users
    h = auth_header(a)
    m = await completed_meeting(api, h)
    slides = next(i for i in m["action_items"] if "slides" in i["task_text"])
    assert slides["needs_review"] is True and slides["owner"] is None

    res = await api.patch(
        f"/api/meetings/{m['id']}/action-items/{slides['id']}",
        headers=h,
        json={"owner": "Anita", "due_date": "2026-11-16", "status": "in_progress"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["owner"], body["due_date"], body["status"]) == (
        "Anita",
        "2026-11-16",
        "in_progress",
    )
    assert body["edited_by_user"] is True and body["needs_review"] is False
    assert body["confirmed"] is False
    assert body["due_date_text"] is None  # original wording untouched

    res = await api.patch(
        f"/api/meetings/{m['id']}/action-items/{slides['id']}", headers=h, json={"confirmed": True}
    )
    assert res.json()["confirmed"] is True

    again = (await api.get(f"/api/meetings/{m['id']}", headers=h)).json()  # "after reload"
    saved = next(i for i in again["action_items"] if i["id"] == slides["id"])
    assert (saved["owner"], saved["status"], saved["confirmed"]) == ("Anita", "in_progress", True)


async def test_confirm_alone_is_not_an_edit(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    m = await completed_meeting(api, h)
    item = m["action_items"][0]
    body = (
        await api.patch(
            f"/api/meetings/{m['id']}/action-items/{item['id']}",
            headers=h,
            json={"confirmed": True},
        )
    ).json()
    assert body["confirmed"] is True and body["edited_by_user"] is False
    assert body["needs_review"] is False


async def test_clear_due_date_and_validation(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    m = await completed_meeting(api, h)
    spec = next(i for i in m["action_items"] if i["due_date"])
    url = f"/api/meetings/{m['id']}/action-items/{spec['id']}"
    assert (await api.patch(url, headers=h, json={"due_date": None})).json()["due_date"] is None
    for bad in (
        {"task_text": ""},
        {"task_text": "x" * 301},
        {"status": "done"},
        {"task_text": None},
    ):
        res = await api.patch(url, headers=h, json=bad)
        assert res.status_code == 422, bad
        assert res.json()["error"]["code"] == "E-GEN-03"


async def test_create_and_delete_task(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    m = await completed_meeting(api, h)
    res = await api.post(
        f"/api/meetings/{m['id']}/action-items",
        headers=h,
        json={
            "task_text": "Book the room",
            "owner": "Priya",
            "due_date": date(2026, 11, 15).isoformat(),
        },
    )
    assert res.status_code == 201
    new = res.json()
    assert new["source"] == "user" and new["confirmed"] is True and new["needs_review"] is False
    assert (
        await api.delete(f"/api/meetings/{m['id']}/action-items/{new['id']}", headers=h)
    ).status_code == 204
    after = (await api.get(f"/api/meetings/{m['id']}", headers=h)).json()
    assert new["id"] not in {i["id"] for i in after["action_items"]}


async def test_confirm_decision(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    m = await completed_meeting(api, h)
    d = m["decisions"][0]
    res = await api.patch(
        f"/api/meetings/{m['id']}/decisions/{d['id']}", headers=h, json={"confirmed": True}
    )
    assert res.status_code == 200 and res.json()["confirmed"] is True


async def test_other_user_cannot_touch_items(api, two_users, auth_header) -> None:
    a, b = two_users
    m = await completed_meeting(api, auth_header(a))
    item, dec = m["action_items"][0], m["decisions"][0]
    hb = auth_header(b)
    calls = [
        ("PATCH", f"/api/meetings/{m['id']}/action-items/{item['id']}", {"confirmed": True}),
        ("DELETE", f"/api/meetings/{m['id']}/action-items/{item['id']}", None),
        ("POST", f"/api/meetings/{m['id']}/action-items", {"task_text": "spoof"}),
        ("PATCH", f"/api/meetings/{m['id']}/decisions/{dec['id']}", {"confirmed": True}),
    ]
    for method, url, body in calls:
        res = await api.request(method, url, headers=hb, json=body)
        assert res.status_code == 404, (method, url)
    # An item id from one meeting cannot be edited through another meeting's URL.
    m2 = await completed_meeting(api, hb)
    res = await api.patch(
        f"/api/meetings/{m2['id']}/action-items/{item['id']}", headers=hb, json={"confirmed": True}
    )
    assert res.status_code == 404
    unchanged = (await api.get(f"/api/meetings/{m['id']}", headers=auth_header(a))).json()
    assert not next(i for i in unchanged["action_items"] if i["id"] == item["id"])["confirmed"]


async def test_my_tasks_filters_and_sorting(api, two_users, auth_header) -> None:  # T-17
    from datetime import timedelta

    a, b = two_users
    h = auth_header(a)
    m = await completed_meeting(api, h)
    today = date.today()
    items = {i["task_text"][:5]: i for i in m["action_items"]}
    url = f"/api/meetings/{m['id']}/action-items"
    # Shape the demo tasks: one overdue, one done, one this week, one undated.
    await api.patch(
        f"{url}/{items['Write']['id']}",
        headers=h,
        json={"due_date": (today - timedelta(days=2)).isoformat()},
    )
    await api.patch(f"{url}/{items['Set u']['id']}", headers=h, json={"status": "completed"})
    await api.patch(
        f"{url}/{items['Creat']['id']}",
        headers=h,
        json={"due_date": (today + timedelta(days=3)).isoformat()},
    )

    def texts(res):
        return [t["task_text"][:5] for t in res.json()["items"]]

    open_tasks = await api.get("/api/action-items", headers=h)
    assert open_tasks.status_code == 200
    assert texts(open_tasks) == ["Write", "Creat", "Updat"]  # due asc, undated last
    first = open_tasks.json()["items"][0]
    assert first["meeting_id"] == m["id"] and first["meeting_title"] == "Capstone sprint planning"
    assert texts(await api.get("/api/action-items?due=overdue", headers=h)) == ["Write"]
    assert texts(await api.get("/api/action-items?due=week", headers=h)) == ["Creat"]
    assert texts(await api.get("/api/action-items?due=none", headers=h)) == ["Updat"]
    assert texts(await api.get("/api/action-items?status=completed", headers=h)) == ["Set u"]
    assert len(texts(await api.get("/api/action-items?status=all", headers=h))) == 4
    assert texts(await api.get("/api/action-items?owner=anit", headers=h)) == ["Creat"]
    assert texts(await api.get("/api/action-items?owner=%25", headers=h)) == []
    assert (await api.get("/api/action-items?status=bogus", headers=h)).status_code == 422
    assert (await api.get("/api/action-items", headers=auth_header(b))).json()["items"] == []


async def test_tasks_assigned_to_me_by_display_name(api, two_users, auth_header) -> None:  # S-08
    a, _ = two_users
    h = auth_header(a)
    await completed_meeting(api, h)

    async def assigned():
        res = await api.get("/api/action-items?assigned=true", headers=h)
        assert res.status_code == 200
        return [(t["task_text"][:5], t["assignment"]) for t in res.json()["items"]]

    assert await assigned() == []  # no display name yet: only linked tasks count
    everything = (await api.get("/api/action-items", headers=h)).json()["items"]
    assert all(t["assignment"] is None for t in everything)

    await api.patch("/api/me", headers=h, json={"display_name": "  anita   Menon "})
    assert await assigned() == [("Creat", "name")]  # owner "Anita" matches the first name
    tagged = (await api.get("/api/action-items", headers=h)).json()["items"]
    assert [t["task_text"][:5] for t in tagged if t["assignment"] == "name"] == ["Creat"]

    await api.patch("/api/me", headers=h, json={"display_name": "Ravindra"})
    assert await assigned() == []  # no partial-name matches


async def test_shared_first_name_is_not_assigned_to_me(api, two_users, auth_header) -> None:
    """S-08: "Anita" is not mine when another Anita took part in that meeting."""
    a, _ = two_users
    h = auth_header(a)
    await api.patch("/api/me", headers=h, json={"display_name": "Anita Menon"})
    await completed_meeting(api, h, participants=("Priya", "Ravi", "Anita Rao"))
    res = await api.get("/api/action-items?assigned=true", headers=h)
    assert res.status_code == 200 and res.json()["items"] == []
    everything = (await api.get("/api/action-items", headers=h)).json()["items"]
    assert everything and all(t["assignment"] is None for t in everything)
