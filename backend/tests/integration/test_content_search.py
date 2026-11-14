"""HIS-03 full-text search over transcripts and notes."""

import uuid

import pytest

from app.services.processing import process_meeting
from tests.integration.conftest import finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def search(api, h, q: str, **extra) -> list[dict]:
    res = await api.get("/api/meetings", params={"q": q, "content": "true", **extra}, headers=h)
    assert res.status_code == 200, res.text
    return res.json()["items"]


async def test_search_inside_transcripts_and_notes(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    mid = await create(api, h)
    other = await create(api, h, title="Unrelated catch-up", text="Hello everyone. " * 40)
    for m in (mid, other):
        await finish_jobs(m)
        await process_meeting(uuid.UUID(m))

    # "harder" is only in the demo transcript (the fake notes of both meetings do not have it).
    items = await search(api, h, "harder")
    assert [i["id"] for i in items] == [mid]
    assert "⟦" in items[0]["snippet"] and "⟧" in items[0]["snippet"]
    assert "harder" in items[0]["snippet"].lower()
    assert await search(api, auth_header(b), "harder") == []  # RLS: never another user's

    # Title-only search (the default) does not look inside transcripts.
    plain = (await api.get("/api/meetings", params={"q": "harder"}, headers=h)).json()["items"]
    assert plain == []

    # Notes are searched too: both meetings have the demo notes ("Firebase was not adopted").
    assert {i["id"] for i in await search(api, h, "firebase")} == {mid, other}

    # Edited transcript text is what is searched.
    await api.patch(
        f"/api/meetings/{other}/transcript",
        json={"segments": [{"idx": 0, "text": "We discussed the zebrafish experiment."}]},
        headers=h,
    )
    assert [i["id"] for i in await search(api, h, "zebrafish")] == [other]

    # Search syntax is handled by websearch_to_tsquery: odd input is safe.
    for q in ['"unclosed', "a & | ! (", "' or 1=1 --", "-firebase"]:
        await search(api, h, q)
    assert await search(api, h, "nothingmatchesthisword") == []
    # Date filters still apply.
    assert await search(api, h, "firebase", **{"from": "2999-01-01"}) == []
