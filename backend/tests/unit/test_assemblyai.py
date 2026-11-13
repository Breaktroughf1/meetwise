import json

import httpx
import pytest

from app.services.providers.assemblyai import AssemblyAIProvider
from app.services.providers.base import ProviderError

pytestmark = pytest.mark.asyncio


def provider(handler) -> AssemblyAIProvider:
    return AssemblyAIProvider("key", transport=httpx.MockTransport(handler), backoff_s=0)


async def test_submit_uploads_audio_then_creates_job() -> None:
    seen: list[tuple[str, str]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.url.path))
        assert req.headers["authorization"] == "key"
        if req.url.path == "/v2/upload":
            assert req.content == b"audio"
            return httpx.Response(200, json={"upload_url": "https://cdn/x"})
        body = req.read()
        assert b'"speaker_labels":true' in body.replace(b" ", b"")
        return httpx.Response(200, json={"id": "job1"})

    assert await provider(handler).submit(b"audio") == "job1"
    assert seen == [("POST", "/v2/upload"), ("POST", "/v2/transcript")]


async def test_submit_sends_word_hints_when_given() -> None:  # STT-05
    bodies: list[bytes] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/v2/upload":
            return httpx.Response(200, json={"upload_url": "https://cdn/x"})
        bodies.append(req.read())
        return httpx.Response(200, json={"id": "job1"})

    await provider(handler).submit(b"audio", word_hints=["Priya", "Supabase"])
    await provider(handler).submit(b"audio")
    with_hints, without = (json.loads(b) for b in bodies)
    assert with_hints["word_boost"] == ["Priya", "Supabase"]
    assert with_hints["boost_param"] == "default"
    assert "word_boost" not in without and "boost_param" not in without


async def test_poll_maps_utterances_and_deletes_transcript() -> None:
    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.method)
        if req.method == "DELETE":
            return httpx.Response(200, json={})
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "audio_duration": 61.6,
                "utterances": [
                    {"speaker": "A", "start": 0, "end": 1500, "text": " Hello there "},
                    {"speaker": "B", "start": 1600, "end": 2000, "text": ""},
                ],
            },
        )

    result = await provider(handler).poll("job1")
    assert result is not None
    assert result.duration_seconds == 62
    assert [(u.speaker, u.start_ms, u.text) for u in result.utterances] == [
        ("Speaker A", 0, "Hello there")
    ]
    assert calls == ["GET", "DELETE"]


async def test_poll_returns_none_while_processing() -> None:
    res = await provider(lambda r: httpx.Response(200, json={"status": "processing"})).poll("j")
    assert res is None


async def test_provider_error_status_raises_stt01() -> None:
    with pytest.raises(ProviderError) as exc:
        await provider(lambda r: httpx.Response(200, json={"status": "error"})).poll("j")
    assert exc.value.code == "E-STT-01"


async def test_three_500s_raise_stt01() -> None:  # TC-13
    attempts = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(500)

    with pytest.raises(ProviderError) as exc:
        await provider(handler).submit(b"audio")
    assert exc.value.code == "E-STT-01"
    assert attempts == 3


async def test_transient_500_then_success_is_retried() -> None:
    responses = iter([httpx.Response(503), httpx.Response(200, json={"status": "processing"})])
    assert await provider(lambda r: next(responses)).poll("j") is None
