"""SupabaseStorage against a mocked HTTP transport, and the Ask flow (SRCH-02) with a stubbed
search: no database or network needed."""

import json
import uuid
from datetime import date

import httpx
import pytest

from app.core.config import get_settings
from app.services import semantic
from app.services.providers.fake import FakeLLMProvider
from app.services.storage import StorageError, SupabaseStorage

pytestmark = pytest.mark.asyncio


def storage_with(handler, monkeypatch) -> SupabaseStorage:
    st = SupabaseStorage(get_settings())
    monkeypatch.setattr(
        st,
        "_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), headers=st._headers),
    )
    return st


async def test_supabase_storage_happy_paths(monkeypatch) -> None:
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.url.path, req.headers.get("x-upsert")))
        if req.method == "GET":
            return httpx.Response(200, content=b"audio")
        if "/upload/sign/" in req.url.path:
            bucket_path = req.url.path.split("/object/upload/sign/")[1]
            return httpx.Response(200, json={"url": f"/object/upload/sign/{bucket_path}?token=t"})
        return httpx.Response(200, json={})

    st = storage_with(handler, monkeypatch)
    await st.upload("u/m/a.mp3", b"x", "audio/mpeg")
    assert await st.download("u/m/a.mp3") == b"audio"
    await st.delete([])  # no request
    await st.delete(["u/m/a.mp3"])
    url = await st.create_upload_url("u/m/b.mp3")
    assert url.endswith("u/m/b.mp3?token=t")
    assert [m for m, _, _ in seen] == ["POST", "GET", "DELETE", "POST"]
    assert seen[0][2] == "false"  # never overwrite


async def test_supabase_storage_errors(monkeypatch) -> None:
    st = storage_with(lambda req: httpx.Response(500), monkeypatch)
    for call in (
        st.upload("p", b"x", "audio/mpeg"),
        st.download("p"),
        st.delete(["p"]),
        st.create_upload_url("p"),
    ):
        with pytest.raises(StorageError) as exc:
            await call
        assert "HTTP 500" in str(exc.value)
    odd = storage_with(
        lambda req: httpx.Response(200, json={"url": "https://evil.example/x"}), monkeypatch
    )
    with pytest.raises(StorageError, match="unexpected"):
        await odd.create_upload_url("u/m/a.mp3")


def hit(i: int, text: str) -> semantic.Hit:
    return semantic.Hit(uuid.uuid4(), f"M{i}", date(2026, 11, 10), i, i * 1000, "Ravi", text, 0.9)


async def test_ask_flow_verifies_citations(monkeypatch) -> None:
    hits = [hit(0, "We picked Supabase for auth and storage."), hit(1, "Lunch is at noon.")]

    async def fake_search(session, query, provider, *, limit):
        return hits

    monkeypatch.setattr(semantic, "search", fake_search)
    good = FakeLLMProvider(
        [
            {
                "found": True,
                "answer": " Supabase. ",
                "citations": [
                    {"excerpt": 1, "quote": "We picked Supabase for auth"},
                    {"excerpt": 1, "quote": "We picked Supabase for auth"},
                    {"excerpt": 2, "quote": "not in the excerpt at all"},
                ],
            }
        ]
    )
    ans = await semantic.ask(None, "db?", None, good)
    assert ans.found and ans.answer == "Supabase." and ans.citations == [hits[0]]  # deduplicated
    assert (
        "<question>" in good.calls[0][1] and "[1] (M0, 2026-11-10, 00:00) Ravi:" in good.calls[0][1]
    )

    for payload in (
        "not json",
        {"found": True, "answer": "x", "citations": []},
        {"found": False, "answer": "", "citations": []},
    ):
        llm = FakeLLMProvider([payload if isinstance(payload, str) else json.dumps(payload)])
        assert (await semantic.ask(None, "q?", None, llm)).found is False


async def test_ask_without_hits_skips_the_llm(monkeypatch) -> None:
    async def none(session, query, provider, *, limit):
        return []

    monkeypatch.setattr(semantic, "search", none)
    llm = FakeLLMProvider()
    assert (await semantic.ask(None, "q?", None, llm)).found is False and llm.calls == []


async def test_supabase_storage_size_ranges_and_stream(monkeypatch) -> None:
    """Media playback: HEAD for the size, Range for a slice, streaming for whole files."""
    body = bytes(range(256)) * 4
    seen: list[tuple[str, str | None]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.headers.get("range")))
        if req.method == "HEAD":
            return httpx.Response(200, headers={"content-length": str(len(body))})
        rng = req.headers.get("range")
        if rng:
            start, end = (int(x) for x in rng.removeprefix("bytes=").split("-"))
            return httpx.Response(206, content=body[start : end + 1])
        return httpx.Response(200, content=body)

    st = storage_with(handler, monkeypatch)
    assert await st.size("u/m/a.mp3") == len(body)
    assert await st.download_range("u/m/a.mp3", 10, 19) == body[10:20]
    assert b"".join([c async for c in st.stream("u/m/a.mp3")]) == body
    assert seen == [("HEAD", None), ("GET", "bytes=10-19"), ("GET", None)]


async def test_supabase_storage_range_fallbacks_and_errors(monkeypatch) -> None:
    body = b"0123456789"
    ignored = storage_with(lambda req: httpx.Response(200, content=body), monkeypatch)
    assert await ignored.download_range("p", 2, 4) == b"234"  # server ignored Range: slice

    missing = storage_with(lambda req: httpx.Response(404), monkeypatch)
    for call in (missing.size("p"), missing.download_range("p", 0, 1)):
        with pytest.raises(StorageError):
            await call
    with pytest.raises(StorageError):
        _ = [c async for c in missing.stream("p")]
    with pytest.raises(StorageError):  # a size that is not a number
        await storage_with(
            lambda req: httpx.Response(200, headers={"content-length": "x"}), monkeypatch
        ).size("p")
