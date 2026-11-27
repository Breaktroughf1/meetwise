"""Structured logging and request IDs. Never log transcript text, notes, emails or tokens."""

import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

_SAFE_EXTRA = (
    "request_id",
    "meeting_id",
    "user_id",
    "stage",
    "error_code",
    "error_type",
    "status_code",
    "duration_ms",
    "method",
    "path",
    "provider",
    "input_tokens",
    "output_tokens",
    # AI diagnostics (metadata only: schema paths, error types, sizes; never content)
    "attempt",
    "finish_reason",
    "output_chars",
    "error_detail",
    "model",
    "device",
    "speakers",
    "compute_type",
    "prompt_version",
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in _SAFE_EXTRA:  # allow-list: only metadata, never content
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger("meetwise")
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    root.propagate = False


DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")
API_CSP = "default-src 'none'; frame-ancestors 'none'"


def install_request_middleware(app: FastAPI, *, production: bool = False) -> None:
    access = logging.getLogger("meetwise.access")

    @app.middleware("http")
    async def _request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        # CORS fetches are unaffected; blocks no-cors embedding of API responses elsewhere.
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if not request.url.path.startswith(DOCS_PATHS):
            # JSON API: nothing may load or frame it; meeting data must not be cached.
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'"
            )
            response.headers["Cache-Control"] = "no-store"
        if production:
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        access.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,  # path only: no query strings
                "status_code": response.status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000),
            },
        )
        return response
