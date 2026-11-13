"""Fallback model (owner request 12 Nov): used when the main model is overloaded or unavailable."""

from types import SimpleNamespace

import pytest
from google.genai import errors

from app.schemas.analysis import MeetingAnalysis
from app.services.providers.base import ProviderError
from app.services.providers.gemini import GeminiProvider
from tests.unit.test_gemini_provider import FakeModels, response

pytestmark = pytest.mark.asyncio


def err(code: int) -> errors.APIError:
    return errors.APIError(code, {"error": {"code": code, "status": "X", "message": "m"}})


def provider(
    outcomes: list[object], fallback: str | None = "gemini-lite"
) -> tuple[GeminiProvider, FakeModels]:
    models = FakeModels(outcomes)
    client = SimpleNamespace(aio=SimpleNamespace(models=models))
    p = GeminiProvider("k", "gemini-main", fallback_model=fallback, backoff_s=0, client=client)  # type: ignore[arg-type]
    return p, models


async def test_overloaded_main_model_falls_back_and_records_the_model_used(caplog) -> None:
    p, models = provider([err(503), err(503), response('{"a": 1}')])
    with caplog.at_level("WARNING", logger="meetwise.providers.gemini"):
        result = await p.generate_json("S", "U", MeetingAnalysis)
    assert [c["model"] for c in models.calls] == ["gemini-main", "gemini-main", "gemini-lite"]
    assert result.model == "gemini-lite"  # stored with the analysis
    record = next(r for r in caplog.records if r.getMessage() == "gemini fallback")
    assert record.model == "gemini-lite" and "gemini-main" in record.error_detail


async def test_retired_main_model_falls_back_immediately() -> None:
    p, models = provider([err(404), response()])
    result = await p.generate_json("S", "U", MeetingAnalysis)
    assert [c["model"] for c in models.calls] == ["gemini-main", "gemini-lite"]
    assert result.model == "gemini-lite"


async def test_rejected_request_also_tries_the_fallback() -> None:
    p, _ = provider([err(400), response()])
    assert (await p.generate_json("S", "U", MeetingAnalysis)).model == "gemini-lite"


@pytest.mark.parametrize("code", [401, 403])
async def test_key_problems_do_not_fall_back(code: int) -> None:
    p, models = provider([err(code)])
    with pytest.raises(ProviderError) as exc:
        await p.generate_json("S", "U", MeetingAnalysis)
    assert exc.value.code == "E-AI-01" and len(models.calls) == 1


async def test_both_models_down_is_an_outage() -> None:
    p, models = provider([err(503)] * 4)
    with pytest.raises(ProviderError) as exc:
        await p.generate_json("S", "U", MeetingAnalysis)
    assert exc.value.code == "E-AI-02"  # the worker retries the job later
    assert len(models.calls) == 4  # 2 attempts per model keeps within the 5-minute limit


async def test_without_a_fallback_the_main_model_gets_three_attempts() -> None:
    p, models = provider([err(503)] * 3, fallback=None)
    with pytest.raises(ProviderError):
        await p.generate_json("S", "U", MeetingAnalysis)
    assert len(models.calls) == 3


async def test_fallback_equal_to_main_model_is_ignored() -> None:
    p, models = provider([err(503)] * 3, fallback="gemini-main")
    with pytest.raises(ProviderError):
        await p.generate_json("S", "U", MeetingAnalysis)
    assert p.fallback_model is None and len(models.calls) == 3


def test_settings_defaults() -> None:
    from app.core.config import Settings
    from app.services.processing import LLM_TIMEOUT_S

    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.llm_model == "gemini-3.5-flash" and s.llm_fallback_model == "gemini-3.1-flash-lite"
    # worst case: 2 models x 2 attempts x request timeout + backoff fits the analysis limit
    assert 4 * s.llm_request_timeout_s + 6 < LLM_TIMEOUT_S
