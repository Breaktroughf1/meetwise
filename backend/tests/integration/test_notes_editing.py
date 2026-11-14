"""REV-02: edit overview, key points, open questions and decisions; edits survive regenerate."""

import uuid

import pytest

from app.services.processing import analyze, process_meeting
from app.services.providers.fake import FakeLLMProvider
from app.services.providers.fake_notes import demo_notes
from tests.integration.conftest import finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def processed(api, h) -> str:
    mid = await create(api, h)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    return mid


async def test_edit_sections_marks_them_and_validates(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    mid = await processed(api, h)
    url = f"/api/meetings/{mid}/analysis"

    res = await api.patch(url, json={"overview": "  Our own summary.  "}, headers=h)
    assert res.status_code == 200
    assert res.json()["overview"] == "Our own summary."
    assert res.json()["edited_sections"] == ["overview"]

    kp = [{"topic": "Stack", "points": ["FastAPI", "React"]}]
    res = await api.patch(
        url, json={"key_points": kp, "open_questions": ["Who owns slides?"]}, headers=h
    )
    assert res.json()["edited_sections"] == ["key_points", "open_questions", "overview"]
    detail = (await api.get(f"/api/meetings/{mid}", headers=h)).json()["analysis"]
    assert detail["key_points"] == kp and detail["open_questions"] == ["Who owns slides?"]

    for bad in [
        {},
        {"overview": ""},
        {"key_points": [{"topic": "x", "points": []}]},
        {"open_questions": ["x" * 401]},
    ]:
        r = await api.patch(url, json=bad, headers=h)
        assert r.status_code == 422 and r.json()["error"]["code"] == "E-GEN-03", bad
    assert (await api.patch(url, json={"overview": "x"}, headers=auth_header(b))).status_code == 404


async def test_edit_before_notes_exist_is_refused(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await create(api, h)
    res = await api.patch(f"/api/meetings/{mid}/analysis", json={"overview": "x"}, headers=h)
    assert res.status_code == 409


async def test_add_edit_delete_decisions(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    mid = await processed(api, h)
    res = await api.post(
        f"/api/meetings/{mid}/decisions", json={"decision_text": " Demo on Monday "}, headers=h
    )
    assert res.status_code == 201
    d = res.json()
    assert d["decision_text"] == "Demo on Monday" and d["source"] == "user"
    assert d["confirmed"] and not d["needs_review"] and d["evidence"] is None

    hb = auth_header(b)
    assert (
        await api.post(f"/api/meetings/{mid}/decisions", json={"decision_text": "x"}, headers=hb)
    ).status_code == 404
    assert (
        await api.delete(f"/api/meetings/{mid}/decisions/{d['id']}", headers=hb)
    ).status_code == 404

    ai = (await api.get(f"/api/meetings/{mid}", headers=h)).json()["decisions"][0]
    r = await api.patch(
        f"/api/meetings/{mid}/decisions/{ai['id']}", json={"decision_text": "Changed"}, headers=h
    )
    assert r.json()["edited_by_user"] is True

    assert (
        await api.delete(f"/api/meetings/{mid}/decisions/{d['id']}", headers=h)
    ).status_code == 204
    assert (
        await api.delete(f"/api/meetings/{mid}/decisions/{d['id']}", headers=h)
    ).status_code == 404
    ids = [x["id"] for x in (await api.get(f"/api/meetings/{mid}", headers=h)).json()["decisions"]]
    assert d["id"] not in ids


async def test_regenerate_keeps_edited_sections(api, two_users, auth_header) -> None:  # AI-11
    a, _ = two_users
    h = auth_header(a)
    mid = await processed(api, h)
    await api.patch(f"/api/meetings/{mid}/analysis", json={"overview": "Mine."}, headers=h)
    assert (await api.post(f"/api/meetings/{mid}/regenerate", headers=h)).status_code == 202

    notes = dict(demo_notes(), overview="New AI overview", open_questions=["New AI question?"])

    async def step(meeting_id: uuid.UUID) -> None:
        await analyze(meeting_id, llm=FakeLLMProvider([notes]))

    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid), analyze_step=step)
    analysis = (await api.get(f"/api/meetings/{mid}", headers=h)).json()["analysis"]
    assert analysis["overview"] == "Mine." and analysis["edited_sections"] == ["overview"]
    assert analysis["open_questions"] == ["New AI question?"]  # not edited: replaced


async def test_no_note_edits_while_regenerating(api, two_users, auth_header) -> None:  # audit v3
    a, _ = two_users
    h = auth_header(a)
    mid = await processed(api, h)
    assert (await api.post(f"/api/meetings/{mid}/regenerate", headers=h)).status_code == 202
    res = await api.patch(f"/api/meetings/{mid}/analysis", json={"overview": "x"}, headers=h)
    assert res.status_code == 409 and res.json()["error"]["code"] == "E-GEN-04"
