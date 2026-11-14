"""SRCH-01 semantic search and SRCH-02 questions across meetings (fake embeddings and LLM)."""

import uuid

import pytest
from sqlalchemy import text

from app.core.db import service_session
from app.services import providers
from app.services.processing import process_meeting
from app.services.providers.fake import FakeLLMProvider
from tests.integration.conftest import finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def processed(api, h, **extra) -> str:
    mid = await create(api, h, **extra)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    return mid


async def test_embeddings_are_stored_and_search_respects_access(
    api, two_users, auth_header
) -> None:
    a, b = two_users
    ha, hb = auth_header(a), auth_header(b)
    mid = await processed(api, ha)
    async with service_session() as s:
        n = await s.scalar(
            text("select count(*) from segment_embeddings where meeting_id = :m"), {"m": mid}
        )
        segs = await s.scalar(
            text("select count(*) from transcript_segments where meeting_id = :m"), {"m": mid}
        )
    assert n == segs > 0

    res = await api.get("/api/search", params={"q": "Supabase Postgres auth storage"}, headers=ha)
    assert res.status_code == 200
    items = res.json()["items"]
    assert items and items[0]["meeting_id"] == mid
    assert "Supabase" in items[0]["text"] and items[0]["title"] == "Capstone sprint planning"
    assert items[0]["score"] > items[-1]["score"] or len(items) == 1
    assert (await api.get("/api/search", params={"q": "Supabase"}, headers=hb)).json()[
        "items"
    ] == []
    assert (await api.get("/api/search", params={"q": "x"}, headers=ha)).status_code == 422


async def test_ask_answers_with_verified_citations_or_not_found(
    api, two_users, auth_header, monkeypatch
):
    a, _ = two_users
    h = auth_header(a)
    await processed(api, h)
    top = (
        await api.get("/api/search", params={"q": "which database did we choose"}, headers=h)
    ).json()["items"][0]

    def llm_returning(payload):
        monkeypatch.setattr(
            providers, "get_llm_provider", lambda settings: FakeLLMProvider([payload])
        )

    llm_returning(
        {
            "found": True,
            "answer": "Supabase.",
            "citations": [{"excerpt": 1, "quote": top["text"][:80]}],
        }
    )
    res = await api.post("/api/ask", json={"question": "which database did we choose?"}, headers=h)
    body = res.json()
    assert res.status_code == 200 and body["found"] is True and body["answer"] == "Supabase."
    assert body["citations"][0]["meeting_id"] == top["meeting_id"]
    assert body["prompt_version"] == "qa-v1.0"

    # A quote that is not in the excerpt is never shown: the answer becomes "not found".
    llm_returning(
        {
            "found": True,
            "answer": "Firebase.",
            "citations": [{"excerpt": 1, "quote": "We chose Firebase for everything"}],
        }
    )
    body = (await api.post("/api/ask", json={"question": "which database?"}, headers=h)).json()
    assert body == {"found": False, "answer": "", "citations": [], "prompt_version": "qa-v1.0"}

    llm_returning({"found": False, "answer": "", "citations": []})
    assert (await api.post("/api/ask", json={"question": "what is the budget?"}, headers=h)).json()[
        "found"
    ] is False


async def test_workspace_members_can_search_shared_meetings(api, two_users, auth_header) -> None:
    a, b = two_users
    ha = auth_header(a, email=f"{a}@example.test")
    hb = auth_header(b, email=f"{b}@example.test")
    ws = (await api.post("/api/workspaces", json={"name": "T"}, headers=ha)).json()["id"]
    inv = (
        await api.post(
            f"/api/workspaces/{ws}/invites", json={"email": f"{b}@example.test"}, headers=ha
        )
    ).json()
    await api.post("/api/workspace-invites/accept", json={"token": inv["token"]}, headers=hb)
    mid = await processed(api, ha, workspace_id=ws)
    items = (await api.get("/api/search", params={"q": "Supabase"}, headers=hb)).json()["items"]
    assert items and {i["meeting_id"] for i in items} == {mid}
