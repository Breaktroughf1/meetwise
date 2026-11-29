from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import __version__
from app.main import create_app


def test_health_is_public_and_reports_dependencies() -> None:
    with patch("app.api.health.database_ok", AsyncMock(return_value=True)):
        res = TestClient(create_app()).get("/api/health")
    assert res.status_code == 200
    assert res.json() == {
        "status": "ok",
        "version": __version__,
        "dependencies": {"database": "ok"},
        "mode": "demo",  # tests run with the fake providers
        "llm_tier": None,  # only reported when Gemini is the LLM provider
    }


def test_health_degraded_when_db_down() -> None:
    with patch("app.api.health.database_ok", AsyncMock(return_value=False)):
        res = TestClient(create_app()).get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "degraded"


def test_health_reports_the_gemini_tier(monkeypatch) -> None:  # AI-03: drives the UI notice
    from app.core.config import get_settings

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_TIER", "free")
    monkeypatch.setenv("AIRGAPPED", "false")  # a cloud provider is refused in air-gapped mode
    get_settings.cache_clear()
    try:
        with patch("app.api.health.database_ok", AsyncMock(return_value=True)):
            body = TestClient(create_app()).get("/api/health").json()
    finally:
        get_settings.cache_clear()
    assert body["llm_tier"] == "free"
