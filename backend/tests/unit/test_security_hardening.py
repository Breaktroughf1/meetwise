"""Security audit fixes (SA-01..SA-07)."""

import uuid

import pytest
from fastapi import Depends, Request
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.limits import RateLimiter
from app.core.security import CurrentUser, get_current_user
from app.main import create_app
from app.services.storage import StorageError, owned_path

U, M = uuid.uuid4(), uuid.uuid4()


def test_owned_path_accepts_only_the_owners_folder() -> None:  # SA-01
    assert owned_path(U, M, f"{U}/{M}/a.mp3") == f"{U}/{M}/a.mp3"
    assert owned_path(U, M, None) is None
    for bad in (
        f"{uuid.uuid4()}/{M}/a.mp3",
        f"{U}/{uuid.uuid4()}/a.mp3",
        f"{U}/{M}/../x/a.mp3",
        f"{U}/{M}//a.mp3",
        "a.mp3",
    ):
        with pytest.raises(StorageError):
            owned_path(U, M, bad)


def test_rate_limiter_sliding_window() -> None:  # SA-03
    rl = RateLimiter()
    for i in range(3):
        rl.check("k", 3, 60, now=100 + i)
    with pytest.raises(AppError) as exc:
        rl.check("k", 3, 60, now=110)
    assert exc.value.code == "E-GEN-05" and exc.value.status_code == 429
    assert exc.value.headers == {"Retry-After": "51"}
    rl.check("k", 3, 60, now=161)  # oldest hit expired
    rl.check("other", 3, 60, now=110)  # keys are independent


@pytest.fixture
def client() -> TestClient:
    app = create_app()

    @app.get("/api/_me")
    async def me(user: CurrentUser = Depends(get_current_user)) -> dict[str, str]:
        return {"id": str(user.id)}

    @app.patch("/api/_echo")
    async def echo(request: Request) -> dict[str, int]:
        return {"bytes": len(await request.body())}

    return TestClient(app)


def test_oversized_upload_is_rejected_before_parsing(client: TestClient, auth_header) -> None:
    limit = get_settings().max_upload_mb  # backend/.env may override the default
    headers = auth_header(U) | {
        "Content-Length": str((limit + 2) * 1024 * 1024),
        "Content-Type": "multipart/form-data; boundary=x",
    }
    res = client.post("/api/meetings", headers=headers, content=b"x")  # SA-02
    assert res.status_code == 413
    assert res.json()["error"] == {
        "code": "E-UPL-02",
        "message": f"This file is larger than {limit} MB.",
        "request_id": "-",
    }


def test_streamed_body_over_limit_is_rejected(client: TestClient) -> None:
    def chunks():
        for _ in range(40):
            yield b"x" * 10_000  # 400 KB without a Content-Length, over the 256 KB default

    res = client.patch("/api/_echo", content=chunks())
    assert res.status_code == 413
    assert res.json()["error"]["code"] == "E-GEN-03"


def test_small_json_body_is_fine(client: TestClient) -> None:
    assert client.patch("/api/_echo", json={"a": 1}).status_code == 200


def test_api_security_headers(client: TestClient) -> None:  # SA-04
    res = client.get("/api/health")
    assert res.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert res.headers["cache-control"] == "no-store"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["cross-origin-resource-policy"] == "same-origin"
    assert "strict-transport-security" not in res.headers  # only in production


def test_production_hides_api_docs_and_sends_hsts() -> None:  # SA-04
    prod = Settings(
        app_env="production",
        stt_provider="assemblyai",
        llm_provider="gemini",
        frontend_origin="https://app.example",
        supabase_url="https://x.supabase.co",
        _env_file=None,
    )
    c = TestClient(create_app(prod))
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(path).status_code == 404
    assert c.get("/api/health").headers["strict-transport-security"].startswith("max-age=")


def test_anonymous_supabase_sessions_are_rejected(client: TestClient, auth_header) -> None:
    res = client.get("/api/_me", headers=auth_header(U, is_anonymous=True))  # SA-06
    assert res.status_code == 401
    assert client.get("/api/_me", headers=auth_header(U, is_anonymous=False)).status_code == 200
