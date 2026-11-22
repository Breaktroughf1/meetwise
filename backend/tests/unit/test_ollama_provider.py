"""Tests for Ollama local LLM provider (offline & air-gapped inference)."""

from typing import Any
import httpx
from pydantic import BaseModel
import pytest

from app.services.providers.base import ProviderError
from app.services.providers.ollama import OllamaProvider

pytestmark = pytest.mark.asyncio


class SampleSchema(BaseModel):
    summary: str
    action_items: list[str]


class MockTransport(httpx.AsyncBaseTransport):
    def __init__(self, responses: list[httpx.Response | Exception]) -> None:
        self.responses = responses
        self.requests: list[httpx.Request] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if not self.responses:
            raise RuntimeError("No more mock responses")
        resp = self.responses.pop(0)
        if isinstance(resp, Exception):
            raise resp
        return resp


async def test_ollama_generate_json_success() -> None:
    expected_json = '{"summary": "Team agreed to ship.", "action_items": ["Deploy on Monday"]}'
    mock_resp = httpx.Response(
        status_code=200,
        json={
            "model": "qwen2.5:7b-instruct-q4_K_M",
            "message": {"role": "assistant", "content": expected_json},
            "done": True,
            "prompt_eval_count": 512,
            "eval_count": 128,
            "total_duration": 1_500_000_000,
        },
    )
    transport = MockTransport([mock_resp])
    client = httpx.AsyncClient(transport=transport)

    provider = OllamaProvider(
        base_url="http://localhost:11434",
        model="qwen2.5:7b-instruct-q4_K_M",
        client=client,
    )

    result = await provider.generate_json("SYSTEM_PROMPT", "USER_TRANSCRIPT", SampleSchema)

    assert result.text == expected_json
    assert result.model == "qwen2.5:7b-instruct-q4_K_M"
    assert result.input_tokens == 512
    assert result.output_tokens == 128
    assert result.finish_reason == "stop"

    # Verify payload format was sent with JSON schema
    assert len(transport.requests) == 1
    req = transport.requests[0]
    import json
    data = json.loads(req.content.decode("utf-8"))
    assert data["model"] == "qwen2.5:7b-instruct-q4_K_M"
    assert data["format"] == SampleSchema.model_json_schema()
    assert data["options"]["num_ctx"] == 16384


async def test_ollama_connect_error() -> None:
    transport = MockTransport([httpx.ConnectError("Connection refused")])
    client = httpx.AsyncClient(transport=transport)

    provider = OllamaProvider(client=client)

    with pytest.raises(ProviderError) as exc_info:
        await provider.generate_json("SYS", "USER", SampleSchema)

    assert exc_info.value.code == "E-AI-01"
    assert "Could not connect to Ollama" in str(exc_info.value)


async def test_ollama_retry_on_server_error() -> None:
    fail_resp = httpx.Response(status_code=500, text="Internal Error")
    succ_resp = httpx.Response(
        status_code=200,
        json={
            "message": {"content": '{"summary": "OK", "action_items": []}'},
            "done": True,
            "prompt_eval_count": 100,
            "eval_count": 50,
        },
    )
    transport = MockTransport([fail_resp, succ_resp])
    client = httpx.AsyncClient(transport=transport)

    provider = OllamaProvider(client=client, retries=2)
    result = await provider.generate_json("SYS", "USER", SampleSchema)

    assert result.text == '{"summary": "OK", "action_items": []}'
    assert len(transport.requests) == 2
