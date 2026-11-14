"""Unit tests for M6/M7 services that need no database: embeddings, email, reminders, analytics,
usage windows."""

from datetime import UTC, date, datetime
from types import SimpleNamespace

import httpx
import pytest

from app.core.config import get_settings
from app.services import email as email_service
from app.services import reminders
from app.services.analytics import clean_props, duration_bucket, track, user_hash
from app.services.providers.base import ProviderError
from app.services.providers.embeddings import DIMENSIONS, GeminiEmbeddingProvider
from app.services.usage import month_window

pytestmark = pytest.mark.asyncio


class StubModels:
    def __init__(self, vectors=None, error: Exception | None = None):
        self.vectors, self.error, self.calls = vectors, error, []

    def embed_content(self, *, model, contents, config):
        self.calls.append((model, list(contents), config.task_type, config.output_dimensionality))
        if self.error:
            raise self.error
        vecs = (
            self.vectors
            if self.vectors is not None
            else [[3.0, 4.0] + [0.0] * (DIMENSIONS - 2)] * len(contents)
        )
        return SimpleNamespace(embeddings=[SimpleNamespace(values=v) for v in vecs])


async def test_gemini_embeddings_batches_normalises_and_sets_task() -> None:
    models = StubModels()
    p = GeminiEmbeddingProvider("k", client=SimpleNamespace(models=models))
    out = await p.embed(["a"] * 150, task="query")
    assert len(out) == 150 and out[0][:2] == [0.6, 0.8]
    assert [len(c[1]) for c in models.calls] == [100, 50]  # batches of 100
    assert models.calls[0][2] == "RETRIEVAL_QUERY" and models.calls[0][3] == DIMENSIONS
    await p.embed(["b"], task="document")
    assert models.calls[-1][2] == "RETRIEVAL_DOCUMENT"


async def test_gemini_embeddings_errors_are_content_free() -> None:
    p = GeminiEmbeddingProvider(
        "k", client=SimpleNamespace(models=StubModels(error=RuntimeError("secret text")))
    )
    with pytest.raises(ProviderError) as exc:
        await p.embed(["x"], task="query")
    assert exc.value.code == "E-AI-02" and "secret" not in str(exc.value)
    bad = GeminiEmbeddingProvider(
        "k", client=SimpleNamespace(models=StubModels(vectors=[[1.0, 2.0]]))
    )
    with pytest.raises(ProviderError) as exc:
        await bad.embed(["x"], task="query")
    assert exc.value.code == "E-AI-01"


async def test_email_off_resend_and_smtp(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "none")
    assert await email_service.send_email("a@x.test", "S", "t", "<p>t</p>", kind="t") is False
    assert email_service.enabled() is False

    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"]
        seen["body"] = request.read()
        return httpx.Response(200 if b"ok@" in seen["body"] else 422, json={})

    real = httpx.AsyncClient
    monkeypatch.setattr(
        email_service.httpx,
        "AsyncClient",
        lambda **kw: real(transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(settings, "email_provider", "resend")
    monkeypatch.setattr(settings, "resend_api_key", __import__("pydantic").SecretStr("re_key"))
    assert await email_service.send_email("ok@x.test", "S", "t", "<p>t</p>", kind="t") is True
    assert seen["auth"] == "Bearer re_key"
    with pytest.raises(email_service.EmailError):
        await email_service.send_email("bad@x.test", "S", "t", "<p>t</p>", kind="t")

    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def send_message(self, msg):
            sent.append(msg["To"])

    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "email_provider", "smtp")
    assert await email_service.send_email("m@x.test", "S", "t", "<p>t</p>", kind="t") is True
    assert sent == [(settings.smtp_host, settings.smtp_port), "m@x.test"]

    class BrokenSMTP(FakeSMTP):
        def send_message(self, msg):
            raise OSError("refused")

    monkeypatch.setattr(email_service.smtplib, "SMTP", BrokenSMTP)
    with pytest.raises(email_service.EmailError):
        await email_service.send_email("m@x.test", "S", "t", "<p>t</p>", kind="t")


async def test_reminders_do_nothing_when_off_or_before_eight(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "none")
    assert await reminders.send_daily_reminders(datetime(2026, 11, 16, 5, 0, tzinfo=UTC)) == 0
    monkeypatch.setattr(settings, "email_provider", "smtp")
    assert (
        await reminders.send_daily_reminders(datetime(2026, 11, 16, 1, 0, tzinfo=UTC)) == 0
    )  # 06:30 IST


async def test_analytics_helpers_and_unknown_events() -> None:
    assert [duration_bucket(s) for s in (None, 60, 900, 2400, 4000)] == [
        "unknown",
        "<10m",
        "10-30m",
        "30-60m",
        ">60m",
    ]
    assert clean_props(
        "processing_completed", {"duration_s": 12, "model": "m" * 99, "x": 1, "chunks": True}
    ) == {
        "duration_s": 12,
        "model": "m" * 40,
    }
    assert len(user_hash("u")) == 64 and user_hash("u") != user_hash("v")
    await track("not_an_event", "u")  # ignored, no database needed


def test_month_window() -> None:
    start, reset = month_window(date(2026, 11, 14))
    assert reset == date(2026, 12, 1) and start.isoformat() == "2026-10-31T18:30:00+00:00"
