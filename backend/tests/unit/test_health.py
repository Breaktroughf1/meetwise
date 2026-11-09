from fastapi.testclient import TestClient

from app import __version__
from app.main import create_app


def test_health_is_public_and_returns_version() -> None:
    client = TestClient(create_app())
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "version": __version__}
