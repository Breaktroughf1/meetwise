import uuid

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    app = create_app()

    @app.get("/api/_whoami")
    async def whoami(user: CurrentUser = Depends(get_current_user)) -> dict[str, str]:
        return {"id": str(user.id)}

    @app.get("/api/_boom")
    async def boom() -> None:
        raise RuntimeError("secret transcript text must not leak")

    @app.get("/api/_too_big")
    async def too_big() -> None:
        raise AppError("E-UPL-02", 413, limit=25)

    return TestClient(app, raise_server_exceptions=False)


def test_valid_token_returns_user(client: TestClient, auth_header) -> None:
    uid = uuid.uuid4()
    res = client.get("/api/_whoami", headers=auth_header(uid))
    assert res.status_code == 200
    assert res.json() == {"id": str(uid)}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic abc"},
        {"Authorization": "Bearer not-a-jwt"},
    ],
)
def test_missing_or_malformed_token_is_401(client: TestClient, headers) -> None:
    res = client.get("/api/_whoami", headers=headers)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "E-AUTH-04"


def test_wrong_secret_expired_and_wrong_audience_are_401(client: TestClient, auth_header) -> None:
    uid = uuid.uuid4()
    for kw in ({"secret": "x" * 40}, {"exp_in": -10}, {"aud": "other"}, {"role": "anon"}):
        res = client.get("/api/_whoami", headers=auth_header(uid, **kw))
        assert res.status_code == 401, kw


def test_error_shape_and_message_params(client: TestClient) -> None:
    res = client.get("/api/_too_big")
    assert res.status_code == 413
    err = res.json()["error"]
    assert err["code"] == "E-UPL-02"
    assert err["message"] == "This file is larger than 25 MB."
    assert err["request_id"] == res.headers["X-Request-ID"]


def test_unexpected_error_hides_details(client: TestClient) -> None:
    res = client.get("/api/_boom")
    assert res.status_code == 500
    body = res.json()["error"]
    assert body["code"] == "E-GEN-01"
    assert "transcript" not in res.text
    assert body["request_id"] in body["message"]


def test_unknown_route_uses_not_found_code(client: TestClient) -> None:
    res = client.get("/api/nope")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "E-GEN-02"


def test_cors_allows_frontend_origin(client: TestClient) -> None:
    res = client.options(
        "/api/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
