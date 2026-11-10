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
    }


def test_health_degraded_when_db_down() -> None:
    with patch("app.api.health.database_ok", AsyncMock(return_value=False)):
        res = TestClient(create_app()).get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "degraded"
