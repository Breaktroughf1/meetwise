"""PRV-03 Download my data."""

import json
import uuid

import pytest

from app.services.processing import process_meeting
from tests.integration.conftest import finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def test_export_has_my_meetings_only(api, two_users, auth_header) -> None:
    a, b = two_users
    mid = await create(api, auth_header(a), title="Sprint planning")
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    other = await create(api, auth_header(b), title="Someone else's meeting")
    fb = await api.put(
        f"/api/meetings/{mid}/feedback",
        json={"rating": "up", "comment": None},
        headers=auth_header(a),
    )
    assert fb.status_code == 200, fb.text

    res = await api.get("/api/me/export", headers=auth_header(a))
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/json")
    assert res.headers["cache-control"] == "no-store"
    assert 'attachment; filename="meetwise-data-' in res.headers["content-disposition"]
    data = json.loads(res.content)
    assert data["format"] == "meetwise-export/1"
    assert data["account"]["id"] == str(a)
    assert [m["id"] for m in data["meetings"]] == [mid]
    m = data["meetings"][0]
    assert m["title"] == "Sprint planning"
    assert m["transcript"] and {"text", "original_text", "speaker"} <= m["transcript"][0].keys()
    assert m["notes"]["overview"]
    assert m["decisions"] and m["action_items"]
    assert m["feedback"]["rating"] == "up"
    assert other not in res.text

    # The other user's export does not contain the first user's meeting.
    theirs = json.loads((await api.get("/api/me/export", headers=auth_header(b))).content)
    assert [x["id"] for x in theirs["meetings"]] == [other]


async def test_export_requires_sign_in(api) -> None:
    assert (await api.get("/api/me/export")).status_code == 401
