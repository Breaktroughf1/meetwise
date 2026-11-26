"""POST /api/meetings/{id}/export-tasks (issue-tracker formats, FSD S-09)."""

import uuid
from datetime import date

import pytest

from app.services.processing import process_meeting
from app.services.providers.fake import DEMO_TRANSCRIPT

pytestmark = pytest.mark.asyncio


async def completed(api, h) -> dict:
    res = await api.post(
        "/api/meetings",
        headers=h,
        data={
            "title": "Capstone sprint planning",
            "meeting_date": date.today().isoformat(),
            "source_type": "pasted_text",
            "consent": "true",
            "participants": ["Priya", "Ravi", "Anita"],
            "text": DEMO_TRANSCRIPT.read_text(),
        },
    )
    mid = res.json()["id"]
    await process_meeting(uuid.UUID(mid))
    return (await api.get(f"/api/meetings/{mid}", headers=h)).json()


@pytest.mark.parametrize("platform", ["github", "linear", "jira", "markdown"])
async def test_export_labels_and_blockquotes(api, two_users, auth_header, platform) -> None:
    a, _ = two_users
    h = auth_header(a)
    m = await completed(api, h)
    res = await api.post(
        f"/api/meetings/{m['id']}/export-tasks", headers=h, json={"platform": platform}
    )
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["platform"] == platform and len(out["items"]) == len(m["action_items"])
    for item, source in zip(out["items"], m["action_items"], strict=True):
        assert item["title"] == source["task_text"]
        assert (
            "meetwise" in item["labels"] and f"confidence:{source['confidence']}" in item["labels"]
        )
        assert ("unconfirmed" in item["labels"]) is (not source["confirmed"])
        assert ("needs-review" in item["labels"]) is source["needs_review"]
        if source["evidence"]:
            assert f"\n> {source['evidence']}" in item["body"]  # a real blockquote
    assert out["raw_markdown"].startswith("# Action Items: Capstone sprint planning")


async def test_export_selected_tasks_and_confirmed_label(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    m = await completed(api, h)
    first = m["action_items"][0]
    await api.patch(
        f"/api/meetings/{m['id']}/action-items/{first['id']}", headers=h, json={"confirmed": True}
    )
    res = await api.post(
        f"/api/meetings/{m['id']}/export-tasks", headers=h, json={"task_ids": [first["id"]]}
    )
    items = res.json()["items"]
    assert [i["title"] for i in items] == [first["task_text"]]
    assert "unconfirmed" not in items[0]["labels"]


async def test_other_users_get_404(api, two_users, auth_header) -> None:
    a, b = two_users
    m = await completed(api, auth_header(a))
    res = await api.post(f"/api/meetings/{m['id']}/export-tasks", headers=auth_header(b), json={})
    assert res.status_code == 404
