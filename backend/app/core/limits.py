"""Abuse limits (security audit SA-02, SA-03): request body size and per-user rate limits."""

import json
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from fastapi import Depends

from app.core.errors import AppError, message_for
from app.core.security import CurrentUser, get_current_user

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]

MB = 1024 * 1024
MULTIPART_OVERHEAD = 1 * MB  # form fields + boundaries around the file


class _TooLarge(BaseException):
    """BaseException so app-level `Exception` handlers cannot turn it into a 500."""


class BodySizeLimitMiddleware:
    """Rejects bodies over the limit with 413 before they are parsed or spooled to disk.

    Checks Content-Length up front and also counts streamed bytes (chunked uploads)."""

    def __init__(
        self,
        app: Callable[..., Awaitable[None]],
        *,
        upload_mb: int,
        default_bytes: int = 256 * 1024,
    ) -> None:
        self.app = app
        self.upload_bytes = upload_mb * MB + MULTIPART_OVERHEAD
        self.upload_mb = upload_mb
        self.default_bytes = default_bytes

    def _limit(self, scope: Scope) -> tuple[int, str]:
        if scope["method"] == "POST" and scope["path"].rstrip("/") == "/api/meetings":
            return self.upload_bytes, "E-UPL-02"
        return self.default_bytes, "E-GEN-03"

    async def _reject(self, send: Send, code: str) -> None:
        body = json.dumps(
            {
                "error": {
                    "code": code,
                    "message": message_for(code, limit=self.upload_mb),
                    "request_id": "-",
                }
            }
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        limit, code = self._limit(scope)
        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            await self._reject(send, code)
            return

        received = 0
        started = False
        exceeded = False

        async def limited_receive() -> Message:
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    exceeded = True
                    raise _TooLarge
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except BaseException:
            # May arrive wrapped in an exception group from middleware task groups.
            if not exceeded:
                raise
            if not started:
                await self._reject(send, code)


class RateLimiter:
    """In-memory sliding window (tests and single-process tools)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_s: float, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        hits = self._hits[key]
        while hits and hits[0] <= now - window_s:
            hits.popleft()
        if len(hits) >= limit:
            retry_after = int(hits[0] + window_s - now) + 1
            raise AppError("E-GEN-05", 429, headers={"Retry-After": str(retry_after)})
        hits.append(now)

    async def acheck(self, key: str, limit: int, window_s: int) -> None:
        self.check(key, limit, window_s)

    def reset(self) -> None:
        self._hits.clear()


class PostgresRateLimiter:
    """Shared limits in Postgres (follow-up R-1): correct across API instances and restarts.
    Uses the service connection and the take_rate_limit() function (atomic per key)."""

    async def acheck(self, key: str, limit: int, window_s: int) -> None:
        from sqlalchemy import text

        from app.core.db import service_session

        async with service_session() as s:
            wait = (
                await s.execute(
                    text("select public.take_rate_limit(:k, :n, :w)"),
                    {"k": key, "n": limit, "w": window_s},
                )
            ).scalar_one()
        if wait:
            raise AppError("E-GEN-05", 429, headers={"Retry-After": str(wait)})


limiter: PostgresRateLimiter | RateLimiter = PostgresRateLimiter()


def rate_limit(action: str, limit: int, window_s: int) -> Callable[..., Awaitable[None]]:
    """FastAPI dependency: at most `limit` calls of `action` per user per window."""

    async def dependency(user: CurrentUser = Depends(get_current_user)) -> None:
        await limiter.acheck(f"{action}:{user.id}", limit, window_s)

    return dependency
