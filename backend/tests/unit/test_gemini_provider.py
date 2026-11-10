"""GeminiProvider contract tests with the real google-genai types and a mocked transport (R-7)."""

import json
from types import SimpleNamespace

import pytest
from google.genai import errors, types

from app.schemas.analysis import MeetingAnalysis
from app.services.providers.base import ProviderError
from app.services.providers.gemini import GeminiProvider

pytestmark = pytest.mark.asyncio


def response(text: str = '{"ok": true}') -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(content=types.Content(role="model", parts=[types.Part(text=text)]))
        ],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=1200, candidates_token_count=300, thoughts_token_count=50
        ),
    )


class FakeModels:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = outcomes
        self.calls: list[dict[str, object]] = []

    async def generate_content(self, **kwargs: object) -> types.GenerateContentResponse:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome  # type: ignore[return-value]


def provider(outcomes: list[object]) -> tuple[GeminiProvider, FakeModels]:
    models = FakeModels(outcomes)
    client = SimpleNamespace(aio=SimpleNamespace(models=models))
    return GeminiProvider("k", "gemini-2.5-flash", backoff_s=0, client=client), models  # type: ignore[arg-type]


def api_error(code: int) -> errors.APIError:
    return errors.APIError(code, {"error": {"code": code, "message": "x", "status": "X"}})


async def test_request_shape_and_usage_mapping() -> None:
    p, models = provider([response('{"overview": "o"}')])
    result = await p.generate_json("SYSTEM", "<transcript>…</transcript>", MeetingAnalysis)
    assert result.text == '{"overview": "o"}'
    assert (result.input_tokens, result.output_tokens) == (1200, 350)  # thinking tokens billed
    call = models.calls[0]
    assert call["model"] == "gemini-2.5-flash" and call["contents"] == "<transcript>…</transcript>"
    config = call["config"]
    assert isinstance(config, types.GenerateContentConfig)  # SDK accepts every field we set
    assert config.system_instruction == "SYSTEM"  # transcript is never in the system prompt
    assert config.response_mime_type == "application/json"
    assert config.temperature == 0.2
    assert config.response_json_schema == MeetingAnalysis.model_json_schema()
    json.dumps(config.response_json_schema)  # serialisable for the API


async def test_rate_limit_then_success_is_retried() -> None:
    p, models = provider([api_error(429), api_error(503), response()])
    assert (await p.generate_json("s", "u", MeetingAnalysis)).text == '{"ok": true}'
    assert len(models.calls) == 3


async def test_outage_after_retries_is_ai02() -> None:  # E-AI-02
    p, _ = provider([api_error(503), TimeoutError(), api_error(500)])
    with pytest.raises(ProviderError) as exc:
        await p.generate_json("s", "u", MeetingAnalysis)
    assert exc.value.code == "E-AI-02"


async def test_bad_request_is_not_retried_and_is_ai01() -> None:
    p, models = provider([api_error(400), response()])
    with pytest.raises(ProviderError) as exc:
        await p.generate_json("s", "SECRET-TRANSCRIPT-LINE", MeetingAnalysis)
    assert exc.value.code == "E-AI-01" and len(models.calls) == 1
    assert "SECRET-TRANSCRIPT-LINE" not in str(exc.value)  # error text never carries content


async def test_empty_response_text_becomes_invalid_json_for_repair() -> None:
    empty = types.GenerateContentResponse(candidates=[])
    p, _ = provider([empty])
    assert (await p.generate_json("s", "u", MeetingAnalysis)).text == ""
