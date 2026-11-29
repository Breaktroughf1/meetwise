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


PROD = dict(
    app_env="production",
    stt_provider="assemblyai",
    llm_provider="gemini",
    frontend_origin="https://meetwise.example",
    supabase_url="https://ref.supabase.co",
    _env_file=None,
)


def test_production_with_paid_real_providers_is_ok() -> None:
    s = Settings(**PROD)
    assert s.gemini_tier == "paid"


def test_async_database_url_and_cors_origins() -> None:
    s = Settings(
        database_url="postgresql://u:p@h:5432/db",
        frontend_origin="http://a.test, https://b.test",
        _env_file=None,
    )
    assert s.async_database_url == "postgresql+asyncpg://u:p@h:5432/db"
    assert s.cors_origins == ["http://a.test", "https://b.test"]


def test_startup_error_never_includes_secret_values(monkeypatch) -> None:  # CLAUDE.md rule 2
    from app.core.config import ConfigError, get_settings

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("STT_PROVIDER", "fake")
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-key-value")
    get_settings.cache_clear()
    try:
        with pytest.raises(ConfigError) as exc:
            get_settings()
        assert "PRV-05" in str(exc.value)
        assert "super-secret-key-value" not in str(exc.value)
        assert exc.value.__cause__ is None and exc.value.__suppress_context__
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    "override",
    [
        {"frontend_origin": "*"},
        {"frontend_origin": "http://meetwise.example"},
        {"frontend_origin": ""},
        {"supabase_url": "http://ref.supabase.co"},
    ],
)
def test_production_requires_https_origins(override) -> None:  # audit SA-05
    with pytest.raises(ValidationError):
        Settings(**(PROD | override))


def test_storage_url_and_docs_flags() -> None:
    s = Settings(supabase_url="https://ref.supabase.co/", _env_file=None)
    assert s.storage_base_url == "https://ref.supabase.co/storage/v1"  # cloud default
    assert Settings(storage_url="http://storage:5000/", _env_file=None).storage_base_url == (
        "http://storage:5000"
    )
    assert Settings(app_env="development", _env_file=None).docs_enabled is True
    assert Settings(app_env="development", api_docs=False, _env_file=None).docs_enabled is False
    assert Settings(app_env="test", api_docs=None, _env_file=None).docs_enabled is False


def test_secrets_never_appear_in_repr() -> None:  # audit v2
    s = Settings(
        database_url="postgresql://u:db-pass-123@h/db",
        gemini_api_key="gem-key-456",
        supabase_jwt_secret="jwt-secret-789",
        supabase_service_role_key="svc-key-0",
        assemblyai_api_key="aai-key-1",
        sentry_dsn="https://k@o.ingest.sentry.io/1",
        _env_file=None,
    )
    text = repr(s) + str(s.model_dump())
    for secret in (
        "db-pass-123",
        "gem-key-456",
        "jwt-secret-789",
        "svc-key-0",
        "aai-key-1",
        "k@o.ingest",
    ):
        assert secret not in text
    assert s.async_database_url == "postgresql+asyncpg://u:db-pass-123@h/db"


# ---------- staging: the hosted beta before the pilot (PLAN-01 Q2, AI-03) ----------

STAGING = {**PROD, "app_env": "staging"}


def test_staging_allows_the_free_gemini_tier() -> None:
    s = Settings(**{**STAGING, "gemini_tier": "free"})
    assert s.hardened and s.app_env == "staging"


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"stt_provider": "fake"}, "fake providers"),
        ({"frontend_origin": "http://meetwise.example"}, "https://"),
        ({"supabase_url": "http://ref.supabase.co"}, "SUPABASE_URL"),
    ],
)
def test_staging_keeps_every_other_production_guard(override, message) -> None:
    with pytest.raises(ValidationError, match=message):
        Settings(**{**STAGING, **override})


def test_hosted_environments_disable_api_docs_and_send_hsts() -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app

    for env in (PROD, {**STAGING, "gemini_tier": "free"}):
        settings = Settings(**{**env, "api_docs": True})
        client = TestClient(create_app(settings))
        assert client.get("/openapi.json").status_code == 404
        assert "max-age" in client.get("/api/health").headers["strict-transport-security"]
    assert not Settings(_env_file=None).hardened


def test_old_audio_upload_path_is_local_only() -> None:  # DD-02
    assert Settings(_env_file=None).audio_upload_via_api
    assert not Settings(**{**STAGING, "gemini_tier": "free"}).audio_upload_via_api
    assert not Settings(**PROD).audio_upload_via_api


def test_storage_public_base() -> None:
    assert Settings(_env_file=None, supabase_url="https://r.supabase.co/").storage_public_base == (
        "https://r.supabase.co/storage/v1"
    )
    assert (
        Settings(_env_file=None, storage_public_url="/storage/v1/").storage_public_base
        == "/storage/v1"
    )


def test_empty_values_mean_default(tmp_path, monkeypatch) -> None:
    """`API_DOCS=` in backend/.env means "use the default" (.env.example); an empty value must not
    fail validation when the file is read directly (e.g. ./meetwise eval)."""
    from app.core.config import Settings

    env = tmp_path / ".env"
    env.write_text("API_DOCS=\nSUPABASE_JWT_SECRET=" + "x" * 40 + "\nADMIN_USER_IDS=\n")
    monkeypatch.delenv("API_DOCS", raising=False)
    s = Settings(_env_file=env)
    assert s.api_docs is None and s.admin_user_ids == ""
    monkeypatch.setenv("API_DOCS", "")
    assert Settings(_env_file=env).api_docs is None
