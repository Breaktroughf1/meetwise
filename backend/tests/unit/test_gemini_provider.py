"""GeminiProvider contract tests with the real google-genai types and a mocked transport (R-7)."""

import itertools
import json
from types import SimpleNamespace

import pytest
from google.genai import errors, types

from app.schemas.analysis import MeetingAnalysis
from app.services.providers.base import ProviderError
from app.services.providers.gemini import GeminiProvider
from app.services.providers.gemini_schema import to_gemini_schema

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
    assert config.response_json_schema == to_gemini_schema(MeetingAnalysis.model_json_schema())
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


# ---------- diagnostics logging (content-free) ----------


async def test_response_is_logged_with_finish_reason_and_sizes_only(caplog) -> None:
    secret = "PRIYA SAID THE SECRET PLAN"
    res = response(json.dumps({"overview": secret}))
    res.candidates[0].finish_reason = types.FinishReason.MAX_TOKENS
    p, _ = provider([res])
    with caplog.at_level("INFO", logger="meetwise.providers.gemini"):
        result = await p.generate_json(
            "SYSTEM", f"<transcript>{secret}</transcript>", MeetingAnalysis
        )
    assert result.finish_reason == "MAX_TOKENS"
    record = next(r for r in caplog.records if r.getMessage() == "gemini response")
    assert record.finish_reason == "MAX_TOKENS" and record.output_chars == len(result.text)
    assert secret not in caplog.text


async def test_api_errors_are_logged_with_status_and_message(caplog) -> None:
    err = errors.APIError(
        400,
        {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "API key not valid."}},
    )
    p, _ = provider([err])
    with (
        caplog.at_level("WARNING", logger="meetwise.providers.gemini"),
        pytest.raises(ProviderError) as exc,
    ):
        await p.generate_json("S", "U", MeetingAnalysis)
    assert "400 INVALID_ARGUMENT: API key not valid." in str(exc.value)
    record = next(r for r in caplog.records if r.getMessage() == "gemini api error")
    assert record.status_code == 400 and "API key not valid" in record.error_detail


async def test_long_quoted_text_in_api_errors_is_redacted() -> None:
    from app.services.providers.gemini import safe_api_error

    echoed = "x" * 60
    err = errors.APIError(
        400,
        {
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": f"Bad value '{echoed}' at 'contents'",
            }
        },
    )
    detail = safe_api_error(err)
    assert echoed not in detail and "<redacted>" in detail and "'contents'" in detail


def test_check_ai_lists_only_generate_content_models() -> None:
    from scripts.check_ai import generate_models

    models = [
        SimpleNamespace(name="models/gemini-b-flash", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/text-embedding", supported_actions=["embedContent"]),
        SimpleNamespace(
            name="models/gemini-a-pro", supported_actions=["countTokens", "generateContent"]
        ),
    ]
    assert generate_models(models) == ["gemini-a-pro", "gemini-b-flash"]


class SDKTimeout(Exception):
    """Stands in for the SDK HTTP client's own timeout type (not OSError/TimeoutError)."""


async def test_sdk_timeouts_are_retried_then_reported_as_outage(caplog) -> None:
    p, models = provider([SDKTimeout(), SDKTimeout(), SDKTimeout()])
    with (
        caplog.at_level("INFO", logger="meetwise.providers.gemini"),
        pytest.raises(ProviderError) as exc,
    ):
        await p.generate_json("S", "U", MeetingAnalysis)
    assert exc.value.code == "E-AI-02" and len(models.calls) == 3
    assert [r.error_type for r in caplog.records if r.getMessage() == "gemini network error"] == [
        "SDKTimeout"
    ] * 3
    assert sum(r.getMessage() == "gemini request" for r in caplog.records) == 3


async def test_programming_errors_are_not_retried() -> None:
    p, models = provider([TypeError("bug")])
    with pytest.raises(TypeError):
        await p.generate_json("S", "U", MeetingAnalysis)
    assert len(models.calls) == 1


def test_real_client_gets_the_request_timeout() -> None:
    p = GeminiProvider("k", "gemini-2.5-flash", request_timeout_s=42)
    assert p._client._api_client._http_options.timeout == 42_000


def test_probe_ends_with_exactly_the_apps_request() -> None:
    from app.services.providers.gemini import request_config
    from scripts.check_ai import probe_steps

    steps = probe_steps("SYSTEM")
    assert steps[0][1] == {}
    assert steps[-1][1] == request_config("SYSTEM", MeetingAnalysis)
    for (_, before), (_, after) in itertools.pairwise(steps):
        assert set(before) <= set(after)  # each step only adds settings


async def test_probe_names_the_rejected_setting(monkeypatch, capsys) -> None:
    import google.genai

    from scripts import check_ai

    sent: list[object] = []

    async def generate_content(**kw: object) -> types.GenerateContentResponse:
        sent.append(kw["config"])
        if getattr(kw["config"], "response_json_schema", None) and len(sent) == 5:
            raise errors.APIError(
                400, {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "bad"}}
            )
        return response('{"ok": true}')

    fake = SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    )
    monkeypatch.setattr(google.genai, "Client", lambda **_kw: fake)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    check_ai.get_settings.cache_clear()
    try:
        assert await check_ai.probe("gemini-x") == 1
    finally:
        check_ai.get_settings.cache_clear()
    out = capsys.readouterr().out
    assert "OK    + small JSON schema" in out
    assert "rejects the setting added in '+ MeetWise schema'" in out
    assert "Reply with ok" in out
    assert len(sent) == 5 + 3  # then each schema variant is tried once
    assert "Schema variants:" in out and "OK    simplified schema (what the app sends)" in out


async def test_probe_stops_on_an_unavailable_model(monkeypatch, capsys) -> None:
    import google.genai

    from scripts import check_ai

    calls: list[object] = []

    async def generate_content(**kw: object) -> types.GenerateContentResponse:
        calls.append(kw)
        raise errors.APIError(
            404, {"error": {"code": 404, "status": "NOT_FOUND", "message": "retired"}}
        )

    fake = SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    )
    monkeypatch.setattr(google.genai, "Client", lambda **_kw: fake)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    check_ai.get_settings.cache_clear()
    try:
        assert await check_ai.probe("gemini-old") == 1
    finally:
        check_ai.get_settings.cache_clear()
    out = capsys.readouterr().out
    assert len(calls) == 1
    assert "cannot be used with this key (HTTP 404)" in out and "accepts" not in out
