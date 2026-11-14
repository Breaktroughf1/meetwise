"""REV-05 edit the transcript, keep the original (TC-25); evidence re-checked after edits."""

import uuid

import pytest

from app.services.processing import analyze, process_meeting
from app.services.providers.fake import FakeLLMProvider
from tests.integration.conftest import finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def processed(api, h) -> str:
    mid = await create(api, h)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    return mid


async def test_edit_keeps_original_and_rechecks_evidence(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    mid = await processed(api, h)
    detail = (await api.get(f"/api/meetings/{mid}", headers=h)).json()
    decisions = [d for d in detail["decisions"] if not d["needs_review"]]
    target, confirmed = decisions[0], decisions[1]
    await api.patch(
        f"/api/meetings/{mid}/decisions/{confirmed['id']}", json={"confirmed": True}, headers=h
    )
    before = (await api.get(f"/api/meetings/{mid}/transcript", headers=h)).json()["segments"]
    seg = next(s for s in before if s["idx"] == target["segment_idx"])
    seg2 = next(s for s in before if s["idx"] == confirmed["segment_idx"])

    res = await api.patch(
        f"/api/meetings/{mid}/transcript",
        json={
            "segments": [
                {"idx": seg["idx"], "text": "  Completely   different words here.  "},
                {"idx": seg2["idx"], "text": "Also replaced."},
            ]
        },
        headers=h,
    )
    assert res.status_code == 200
    after = {s["idx"]: s for s in res.json()["segments"]}
    assert after[seg["idx"]]["text"] == "Completely different words here."
    assert after[seg["idx"]]["original_text"] == seg["text"] and after[seg["idx"]]["edited"]
    untouched = next(s for s in after.values() if s["idx"] not in (seg["idx"], seg2["idx"]))
    assert not untouched["edited"]

    again = (await api.get(f"/api/meetings/{mid}/transcript", headers=h)).json()["segments"]
    assert {s["idx"]: s["original_text"] for s in again} == {s["idx"]: s["text"] for s in before}

    by_id = {
        d["id"]: d for d in (await api.get(f"/api/meetings/{mid}", headers=h)).json()["decisions"]
    }
    assert by_id[target["id"]]["needs_review"] is True  # evidence no longer in the transcript
    assert by_id[confirmed["id"]]["needs_review"] is False  # confirmed by the user: left alone

    url = f"/api/meetings/{mid}/transcript"
    for bad in [
        {"segments": []},
        {"segments": [{"idx": 99999, "text": "x"}]},
        {"segments": [{"idx": 0, "text": ""}]},
        {"segments": [{"idx": 0, "text": "   "}]},
    ]:
        r = await api.patch(url, json=bad, headers=h)
        assert r.status_code == 422 and r.json()["error"]["code"] == "E-GEN-03", bad
    r = await api.patch(url, json={"segments": [{"idx": 0, "text": "x"}]}, headers=auth_header(b))
    assert r.status_code == 404


async def test_no_edits_while_processing(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await create(api, h)
    r = await api.patch(
        f"/api/meetings/{mid}/transcript", json={"segments": [{"idx": 0, "text": "x"}]}, headers=h
    )
    assert r.status_code == 409


async def test_regenerate_uses_edited_text(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await processed(api, h)
    await api.patch(
        f"/api/meetings/{mid}/transcript",
        json={"segments": [{"idx": 0, "text": "Edited opening line."}]},
        headers=h,
    )
    await api.post(f"/api/meetings/{mid}/regenerate", headers=h)
    llm = FakeLLMProvider()

    async def step(meeting_id: uuid.UUID) -> None:
        await analyze(meeting_id, llm=llm)

    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid), analyze_step=step)
    assert "Edited opening line." in llm.calls[0][1]
