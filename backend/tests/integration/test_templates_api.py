"""Meeting templates (user-managed): CRUD, ownership 404s, meeting creation and filtering."""

import uuid
from datetime import date

import pytest

from app.services.processing import process_meeting
from app.services.providers.fake import DEMO_TRANSCRIPT

pytestmark = pytest.mark.asyncio

INSTRUCTIONS = "Group key points under Problem, Proposal and Risks; list unresolved debates."


async def create_template(api, h, **overrides):
    body = {"name": "Architecture review", "description": "Design reviews"} | overrides
    body.setdefault("instructions", INSTRUCTIONS)
    return await api.post("/api/templates", headers=h, json=body)


async def paste_meeting(api, h, template: str = "general"):
    return await api.post(
        "/api/meetings",
        headers=h,
        data={
            "title": "Design review",
            "meeting_date": date.today().isoformat(),
            "source_type": "pasted_text",
            "consent": "true",
            "template": template,
            "text": DEMO_TRANSCRIPT.read_text(),
        },
    )


async def test_builtins_listed_and_custom_crud(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    listed = (await api.get("/api/templates", headers=h)).json()["items"]
    assert [t["slug"] for t in listed if t["is_builtin"]] == [
        "general",
        "sprint_planning",
        "sales_bant",
        "one_on_one",
        "executive_brief",
    ]
    assert not [t for t in listed if not t["is_builtin"]]

    res = await create_template(api, h, name="  Architecture   review ")
    assert res.status_code == 201
    tpl = res.json()
    assert tpl["slug"] == "architecture_review" and tpl["name"] == "Architecture review"
    assert tpl["is_builtin"] is False and tpl["meeting_count"] == 0

    again = (await create_template(api, h)).json()
    assert again["slug"] == "architecture_review_2"  # unique per user

    res = await api.patch(
        f"/api/templates/{tpl['id']}", headers=h, json={"description": "Weekly design review"}
    )
    assert res.status_code == 200 and res.json()["description"] == "Weekly design review"
    assert res.json()["slug"] == tpl["slug"]  # renaming never changes the slug

    assert (await api.delete(f"/api/templates/{tpl['id']}", headers=h)).status_code == 204
    assert (await api.get(f"/api/templates/{tpl['id']}", headers=h)).status_code == 404


async def test_other_users_templates_are_not_found(api, two_users, auth_header) -> None:
    a, b = two_users
    tpl = (await create_template(api, auth_header(a))).json()
    hb = auth_header(b)
    for method, kwargs in (
        ("get", {}),
        ("patch", {"json": {"name": "Mine now"}}),
        ("delete", {}),
    ):
        res = await getattr(api, method)(f"/api/templates/{tpl['id']}", headers=hb, **kwargs)
        assert res.status_code == 404, method
    assert not [
        t
        for t in (await api.get("/api/templates", headers=hb)).json()["items"]
        if not t["is_builtin"]
    ]
    # And A's template is untouched.
    assert (await api.get(f"/api/templates/{tpl['id']}", headers=auth_header(a))).json()[
        "name"
    ] == "Architecture review"


async def test_validation(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    assert (await create_template(api, h, instructions="too short")).status_code == 422
    assert (await create_template(api, h, name="   ")).status_code == 422
    assert (await create_template(api, h, slug="general")).status_code == 422  # built-in slug
    assert (await create_template(api, h, slug="Bad Slug!")).status_code == 422
    assert (await create_template(api, h, instructions="x" * 4001)).status_code == 422


async def test_meetings_accept_only_builtin_or_own_templates(api, two_users, auth_header) -> None:
    a, b = two_users
    ha, hb = auth_header(a), auth_header(b)
    tpl = (await create_template(api, ha)).json()

    ok = await paste_meeting(api, ha, tpl["slug"])
    assert ok.status_code == 201
    assert (await paste_meeting(api, ha, "sales_bant")).status_code == 201
    assert (await paste_meeting(api, ha, "not_a_template")).status_code == 422
    assert (await paste_meeting(api, hb, tpl["slug"])).status_code == 422  # A's, not B's
    assert (await paste_meeting(api, ha, "x" * 65)).status_code == 422

    mid = ok.json()["id"]
    await process_meeting(uuid.UUID(mid))
    detail = (await api.get(f"/api/meetings/{mid}", headers=ha)).json()
    assert detail["status"] == "completed" and detail["template"] == tpl["slug"]

    listed = (await api.get(f"/api/meetings?template={tpl['slug']}", headers=ha)).json()["items"]
    assert [m["id"] for m in listed] == [mid]
    dash = (await api.get("/api/dashboard", headers=ha)).json()
    assert dash["by_template"] == {tpl["slug"]: 1, "sales_bant": 1}
    counted = next(
        t
        for t in (await api.get("/api/templates", headers=ha)).json()["items"]
        if t["id"] == tpl["id"]
    )
    assert counted["meeting_count"] == 1

    # Deleting the template keeps the meeting and its notes.
    assert (await api.delete(f"/api/templates/{tpl['id']}", headers=ha)).status_code == 204
    kept = (await api.get(f"/api/meetings/{mid}", headers=ha)).json()
    assert kept["status"] == "completed" and kept["action_items"]


async def test_template_limit(api, two_users, auth_header, monkeypatch) -> None:
    from app.api import templates

    monkeypatch.setattr(templates, "MAX_CUSTOM_TEMPLATES", 2)
    a, _ = two_users
    h = auth_header(a)
    assert (await create_template(api, h)).status_code == 201
    assert (await create_template(api, h)).status_code == 201
    assert (await create_template(api, h)).status_code == 400
