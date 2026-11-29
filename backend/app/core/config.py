"""Application settings from environment variables / backend/.env (see .env.example)."""

import ipaddress
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # staging = the hosted beta before the pilot: production rules, but the Gemini free tier is
    # allowed (PLAN-01 Q2, AI-03; the UI then says so). production requires paid tiers (PRV-05).
    app_env: Literal["development", "test", "staging", "production"] = "development"
    frontend_origin: str = "http://localhost:5173"  # comma-separated list allowed

    supabase_url: str = "http://127.0.0.1:54321"
    supabase_anon_key: str = ""
    # Secrets are SecretStr so they never appear in reprs, tracebacks or logs.
    supabase_service_role_key: SecretStr = SecretStr("")
    supabase_jwt_secret: SecretStr = SecretStr("")  # HS256; if empty, verify via JWKS
    supabase_jwt_issuer: str = ""  # optional; checked when set
    database_url: SecretStr = SecretStr("postgresql://postgres:postgres@127.0.0.1:54322/postgres")
    storage_bucket: str = "meeting-audio"
    # Storage API base URL. Empty = "<SUPABASE_URL>/storage/v1" (Supabase cloud). Locally the API
    # talks to the storage container directly; storage is not exposed through the public gateway.
    storage_url: str = ""
    # Storage address as the browser sees it, for direct uploads (DD-02). Empty: the Supabase
    # project's /storage/v1. The local Docker stack uses "/storage/v1" (same origin via nginx).
    storage_public_url: str = ""
    # Interactive API docs (/docs). Default: on only in development; the Docker stack turns it off.
    api_docs: bool | None = None

    @field_validator("api_docs", mode="before")
    @classmethod
    def _empty_means_default(cls, v: object) -> object:
        """`API_DOCS=` (empty, as in .env.example) means "on in development only"."""
        return None if isinstance(v, str) and not v.strip() else v

    stt_provider: Literal["assemblyai", "faster-whisper", "whisper", "fake"] = "fake"
    assemblyai_api_key: SecretStr = SecretStr("")
    faster_whisper_model: str = "large-v3-turbo"
    faster_whisper_device: str = "cuda"
    faster_whisper_compute_type: str = "int8_float16"
    # STT-03: local speaker detection for faster-whisper (pip extra "diarization").
    stt_diarization: Literal["off", "pyannote"] = "off"
    diarization_model: str = "pyannote/speaker-diarization-community-1"
    # auto: the GPU when the CUDA build of PyTorch sees one (up --gpu --diarize), else the CPU.
    diarization_device: Literal["auto", "cpu", "cuda"] = "auto"
    hf_token: SecretStr = SecretStr("")  # only for the first (gated) model download

    llm_provider: Literal["gemini", "ollama", "fake"] = "fake"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_tier: Literal["paid", "free"] = "paid"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct-q4_K_M"
    airgapped: bool = False
    # gemini-2.5-flash is retired for new API keys (decision AI-01, 12 Nov 2026).
    llm_model: str = "gemini-3.5-flash"
    embedding_model: str = "gemini-embedding-001"  # SRCH-01 (768 dimensions)
    # ENG-03: salt for pseudonymous analytics user hashes (any long random string; secret).
    analytics_salt: SecretStr = SecretStr("")
    # M8 analytics dashboard: comma-separated user ids allowed to see aggregate metrics.
    admin_user_ids: str = ""
    # ENG-01 email (reminders, workspace invitations): "smtp" (local Mailpit), "resend" (cloud,
    # PLAN-01 Q3) or "none". LINK_SECRET signs unsubscribe links.
    email_provider: Literal["none", "smtp", "resend"] = "none"
    email_from: str = "MeetWise <no-reply@meetwise.local>"
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    resend_api_key: SecretStr = SecretStr("")
    link_secret: SecretStr = SecretStr("")
    # Used automatically when the main model is overloaded or unavailable; "" turns it off.
    llm_fallback_model: str = "gemini-3.1-flash-lite"
    # One Gemini request; 2 models x 2 attempts must fit in the 5-minute analysis limit (FSD §3).
    llm_request_timeout_s: float = Field(default=60.0, gt=0)

    # Shown in pg_stat_activity; the Docker worker uses meetwise-worker (monitoring, test guard).
    db_application_name: str = "meetwise-api"

    max_upload_mb: int = Field(default=50, gt=0)
    max_audio_min: int = Field(default=60, gt=0)  # AI-08: long meetings are chunked
    # OPS-02 / BR-18: audio minutes per user per calendar month (IST); 0 = no cap.
    monthly_audio_minutes: int = Field(default=300, ge=0)
    max_transcript_chars: int = Field(default=120_000, gt=0)
    # RR-5: optional ClamAV scan of uploaded files (compose profile `scan`). Fails closed.
    malware_scan_enabled: bool = False
    clamd_host: str = "clamav"
    clamd_port: int = Field(default=3310, gt=0, lt=65536)
    clamd_timeout_s: float = Field(default=60.0, gt=0)
    # BR-06: at most this many meetings per user process at once (others wait their turn), and a
    # global cap protecting the machine. In-process limits: one API instance (DD-01).
    max_processing_per_user: int = Field(default=2, gt=0)
    max_processing_total: int = Field(default=4, gt=0)
    # Durable job worker (T-08, ADR-006). The Docker stack runs it as a separate `worker`
    # service (WORKER_ENABLED=false on the API); a single-service deploy runs it in-process.
    worker_enabled: bool = True
    worker_poll_seconds: float = Field(default=1.0, gt=0)
    job_lease_seconds: int = Field(default=90, ge=10)
    job_max_attempts: int = Field(default=3, ge=1)

    sentry_dsn: SecretStr = SecretStr("")  # error reporting; off when empty (follow-up R-8)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origin.split(",") if o.strip()]

    @property
    def admin_ids(self) -> set[str]:
        return {i.strip().lower() for i in self.admin_user_ids.split(",") if i.strip()}

    @property
    def storage_base_url(self) -> str:
        return (self.storage_url or self.supabase_url.rstrip("/") + "/storage/v1").rstrip("/")

    @property
    def docs_enabled(self) -> bool:
        return self.app_env == "development" if self.api_docs is None else self.api_docs

    @property
    def async_database_url(self) -> str:
        url = self.database_url.get_secret_value()
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+asyncpg://" + url[len(prefix) :]
        return url

    @property
    def storage_public_base(self) -> str:
        return (self.storage_public_url or self.supabase_url.rstrip("/") + "/storage/v1").rstrip(
            "/"
        )

    @property
    def audio_upload_via_api(self) -> bool:
        """The old multipart audio upload (DD-02 demo debt): local and tests only; hosted
        environments accept audio through signed direct uploads only."""
        return not self.hardened

    @property
    def hardened(self) -> bool:
        """Hosted environments: no API explorer, HSTS on, strict config guards."""
        return self.app_env in ("staging", "production")

    @model_validator(mode="after")
    def _production_guards(self) -> "Settings":
        """PRV-05 / TC-30: hosted environments use real providers and https; production also
        requires the paid AI tier (staging may use the free tier with the honest notice)."""
        if self.airgapped:
            self._check_airgapped()
        if self.app_env == "production" and self.gemini_tier != "paid":
            raise ValueError("APP_ENV=production requires GEMINI_TIER=paid (PRV-05)")
        if self.hardened:
            env = f"APP_ENV={self.app_env}"
            if self.stt_provider == "fake" or self.llm_provider == "fake":
                raise ValueError(f"{env} cannot use the fake providers (PRV-05)")
            bad = [o for o in self.cors_origins if o == "*" or not o.startswith("https://")]
            if bad or not self.cors_origins:
                raise ValueError(f"{env} needs FRONTEND_ORIGIN as https:// origins")
            if not self.supabase_url.startswith("https://"):
                raise ValueError(f"{env} needs an https:// SUPABASE_URL")
        return self

    def _check_airgapped(self) -> None:
        """AUD-01: AIRGAPPED=true is a promise that no meeting content leaves the host, so a
        setting that would break it stops start-up instead of being silently ignored."""
        problems = []
        if self.llm_provider not in ("ollama", "fake"):
            problems.append("LLM_PROVIDER must be ollama")
        if self.stt_provider not in ("faster-whisper", "whisper", "fake"):
            problems.append("STT_PROVIDER must be faster-whisper")
        if not _is_local_url(self.ollama_base_url):
            problems.append("OLLAMA_BASE_URL must point to this host or a private network")
        if self.email_provider == "resend":
            problems.append("EMAIL_PROVIDER=resend sends mail through an external service")
        if self.email_provider == "smtp" and not _is_local_url(f"smtp://{self.smtp_host}"):
            # Reminder digests carry task text and meeting titles.
            problems.append("SMTP_HOST must be on this host or a private network")
        if self.sentry_dsn.get_secret_value():
            problems.append("SENTRY_DSN sends error reports to an external service")
        if problems:
            raise ValueError("AIRGAPPED=true but: " + "; ".join(problems))


def _is_local_url(url: str) -> bool:
    """Loopback, private or link-local IPs, and single-label or Docker-internal host names."""
    host = (urlsplit(url).hostname or "").lower()
    if not host:
        return False
    if host == "localhost" or host.endswith(".docker.internal") or "." not in host:
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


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
