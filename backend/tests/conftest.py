import os
import time
import uuid
from typing import Any

import jwt
import pytest

os.environ["APP_ENV"] = "test"
os.environ["STT_PROVIDER"] = "fake"
os.environ["LLM_PROVIDER"] = "fake"
os.environ["SUPABASE_JWT_SECRET"] = "test-secret-at-least-32-characters-long!!"
os.environ["SUPABASE_JWT_ISSUER"] = ""  # test tokens carry no issuer
os.environ.setdefault("API_DOCS", "true")
os.environ["WORKER_ENABLED"] = "false"  # tests drive the worker explicitly

TEST_SECRET = os.environ["SUPABASE_JWT_SECRET"]


def make_token(
    user_id: uuid.UUID | str,
    *,
    secret: str = TEST_SECRET,
    role: str = "authenticated",
    aud: str = "authenticated",
    exp_in: int = 3600,
    **extra: Any,
) -> str:
    now = int(time.time())
    payload = {"sub": str(user_id), "role": role, "aud": aud, "iat": now, "exp": now + exp_in}
    payload.update(extra)
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture
def auth_header():
    def _make(user_id: uuid.UUID | str, **kw: Any) -> dict[str, str]:
        return {"Authorization": f"Bearer {make_token(user_id, **kw)}"}

    return _make


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    # Shared limits live in Postgres keyed by user id; each test uses fresh users.
    yield
