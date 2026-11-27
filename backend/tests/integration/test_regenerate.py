"""AI-11 regenerate analysis (BR-14, TC-24)."""

import copy
import uuid

import pytest
from sqlalchemy import select

from app.core.db import service_session
from app.models import Analysis
from app.services.processing import analyze, process_meeting
from app.services.providers.fake import FakeLLMProvider
from app.services.providers.fake_notes import demo_notes
from tests.integration.conftest import active_jobs, finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def test_regenerate_keeps_edited_and_confirmed_items(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    mid = await create(api, h)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    detail = (await api.get(f"/api/meetings/{mid}", headers=h)).json()
    items = detail["action_items"]
    edited, confirmed, *untouched = items
    r = await api.patch(
        f"/api/meetings/{mid}/action-items/{edited['id']}", json={"owner": "Priya"}, headers=h
    )
    assert r.status_code == 200
    r = await api.patch(
        f"/api/meetings/{mid}/action-items/{confirmed['id']}", json={"confirmed": True}, headers=h
    )
    assert r.status_code == 200

    # Other users cannot regenerate (404, not 403), and nothing is queued for them.
    assert (
        await api.post(f"/api/meetings/{mid}/regenerate", headers=auth_header(b))
    ).status_code == 404

    res = await api.post(f"/api/meetings/{mid}/regenerate", headers=h)
    assert res.status_code == 202 and res.json()["status"] == "analyzing"
    assert await active_jobs(mid) == [("analyze", "queued")]
    again = await api.post(f"/api/meetings/{mid}/regenerate", headers=h)
    assert again.status_code == 409 and again.json()["error"]["code"] == "E-GEN-04"

    # The new run returns the edited task again (a duplicate: skipped) and one new task.
    notes = copy.deepcopy(demo_notes())
    first = next(t for t in notes["action_items"] if t["task"] == edited["task_text"])
    new_task = dict(first, task="Prepare the demo script for Saturday", owner=None)
    notes["action_items"] = [first, new_task]

    async def step(meeting_id: uuid.UUID) -> None:
        await analyze(meeting_id, llm=FakeLLMProvider([notes]))

    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid), analyze_step=step)

    after = (await api.get(f"/api/meetings/{mid}", headers=h)).json()
    assert after["status"] == "completed"
    by_id = {i["id"]: i for i in after["action_items"]}
    assert by_id[edited["id"]]["owner"] == "Priya"  # edited: kept as the user left it
    assert confirmed["id"] in by_id  # confirmed: kept
    assert not any(u["id"] in by_id for u in untouched)  # unconfirmed + unedited: replaced
    texts = [i["task_text"] for i in after["action_items"]]
    assert texts.count(edited["task_text"]) == 1  # de-duplicated
    assert "Prepare the demo script for Saturday" in texts
    async with service_session() as s:
        versions = (
            (
                await s.execute(
                    select(Analysis.is_current).where(Analysis.meeting_id == uuid.UUID(mid))
                )
            )
            .scalars()
            .all()
        )
    assert sorted(versions) == [False, True]  # a new analysis version; the old one is kept


async def test_regenerate_only_when_completed(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await create(api, h)  # still processing
    res = await api.post(f"/api/meetings/{mid}/regenerate", headers=h)
    assert res.status_code == 409 and res.json()["error"]["code"] == "E-GEN-04"
