from decimal import Decimal

import pytest

from app.core.config import Settings
from app.services.providers import get_llm_provider, get_stt_provider
from app.services.providers.fake import FakeLLMProvider, FakeTranscriptionProvider
from app.services.providers.gemini import estimate_cost


def test_cost_estimate_for_flash() -> None:
    assert estimate_cost("gemini-2.5-flash", 1_000_000, 100_000) == Decimal("0.55000")
    assert estimate_cost("unknown-model", 10, 10) is None


def test_fake_providers_by_default() -> None:
    s = Settings(_env_file=None)
    assert isinstance(get_llm_provider(s), FakeLLMProvider)
    assert isinstance(get_stt_provider(s), FakeTranscriptionProvider)


def test_free_gemini_tier_is_refused_even_outside_production() -> None:
    s = Settings(_env_file=None, llm_provider="gemini", gemini_tier="free", gemini_api_key="x")
    with pytest.raises(RuntimeError, match="free Gemini tier"):
        get_llm_provider(s)
