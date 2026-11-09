import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_refuses_free_gemini_tier() -> None:  # TC-30
    with pytest.raises(ValidationError, match="GEMINI_TIER=paid"):
        Settings(
            app_env="production",
            gemini_tier="free",
            stt_provider="assemblyai",
            llm_provider="gemini",
            _env_file=None,
        )


def test_production_refuses_fake_providers() -> None:
    with pytest.raises(ValidationError, match="fake providers"):
        Settings(app_env="production", stt_provider="fake", llm_provider="gemini", _env_file=None)


def test_production_with_paid_real_providers_is_ok() -> None:
    s = Settings(
        app_env="production", stt_provider="assemblyai", llm_provider="gemini", _env_file=None
    )
    assert s.gemini_tier == "paid"


def test_async_database_url_and_cors_origins() -> None:
    s = Settings(
        database_url="postgresql://u:p@h:5432/db",
        frontend_origin="http://a.test, https://b.test",
        _env_file=None,
    )
    assert s.async_database_url == "postgresql+asyncpg://u:p@h:5432/db"
    assert s.cors_origins == ["http://a.test", "https://b.test"]
