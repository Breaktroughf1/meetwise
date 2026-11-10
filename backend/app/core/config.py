"""Application settings from environment variables / backend/.env (see .env.example)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    frontend_origin: str = "http://localhost:5173"  # comma-separated list allowed

    supabase_url: str = "http://127.0.0.1:54321"
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""  # HS256; if empty, tokens are verified via JWKS
    supabase_jwt_issuer: str = ""  # optional; checked when set
    database_url: str = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
    storage_bucket: str = "meeting-audio"

    stt_provider: Literal["assemblyai", "fake"] = "fake"
    assemblyai_api_key: str = ""
    llm_provider: Literal["gemini", "fake"] = "fake"
    gemini_api_key: str = ""
    gemini_tier: Literal["paid", "free"] = "paid"
    llm_model: str = "gemini-2.5-flash"

    max_upload_mb: int = Field(default=25, gt=0)
    max_audio_min: int = Field(default=30, gt=0)
    max_transcript_chars: int = Field(default=120_000, gt=0)

    sentry_dsn: str = ""  # error reporting; off when empty (follow-up R-8)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origin.split(",") if o.strip()]

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+asyncpg://" + url[len(prefix) :]
        return url

    @model_validator(mode="after")
    def _production_guards(self) -> "Settings":
        """PRV-05 / TC-30: production must use paid AI tiers and real providers."""
        if self.app_env == "production":
            if self.gemini_tier != "paid":
                raise ValueError("APP_ENV=production requires GEMINI_TIER=paid (PRV-05)")
            if self.stt_provider == "fake" or self.llm_provider == "fake":
                raise ValueError("APP_ENV=production cannot use the fake providers (PRV-05)")
            bad = [o for o in self.cors_origins if o == "*" or not o.startswith("https://")]
            if bad or not self.cors_origins:
                raise ValueError("APP_ENV=production needs FRONTEND_ORIGIN as https:// origins")
            if not self.supabase_url.startswith("https://"):
                raise ValueError("APP_ENV=production needs an https:// SUPABASE_URL")
        return self


class ConfigError(RuntimeError):
    """Invalid configuration. The message lists problems only, never the (secret) values."""


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'settings'}: {e['msg']}" for e in exc.errors()
        )
        # `from None`: the original error repr includes every setting value, secrets included.
        raise ConfigError(f"Invalid configuration: {problems}") from None
