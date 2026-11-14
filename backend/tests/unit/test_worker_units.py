"""The job worker's control flow with fake queue operations (no database): success, retryable
and permanent failures, crashes, and stage skipping."""

import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from app.services import jobs as queue
from app.services.processing import StageFailed
from app.worker import runner

pytestmark = pytest.mark.asyncio


class Recorder:
    def __init__(self, status="analyzing"):
        self.calls: list[tuple] = []
        self.status = status


@pytest.fixture
def rec(monkeypatch):
    r = Recorder()

    @asynccontextmanager
    async def fake_session():
        async def execute(*a, **kw):
            return SimpleNamespace(scalar_one_or_none=lambda: r.status)

        yield SimpleNamespace(execute=execute)

    async def record(name, *args):
        r.calls.append((name, *args))

    monkeypatch.setattr(runner, "service_session", fake_session)
    for name in ("heartbeat", "release"):
        monkeypatch.setattr(queue, name, lambda job_id, _n=name: record(_n, job_id))
    monkeypatch.setattr(queue, "complete", lambda s, job_id: record("complete", job_id))
    monkeypatch.setattr(queue, "fail", lambda s, job_id, code: record("fail", job_id, code))
    monkeypatch.setattr(queue, "enqueue", lambda s, mid, t: record("enqueue", t))
    monkeypatch.setattr(
        queue, "retry_later", lambda job_id, code, delay: record("retry", code, delay)
    )

    async def fake_set(mid, **values):
        r.calls.append(("set", values))

    async def fake_track(event, user, **props):
        r.calls.append(("track", event, props))

    monkeypatch.setattr(runner, "_set", fake_set)
    monkeypatch.setattr(runner, "track", fake_track)
    return r


def job(job_type=queue.TRANSCRIBE, attempts=1):
    return queue.ClaimedJob(id=7, meeting_id=uuid.uuid4(), type=job_type, attempts=attempts)


def worker(handler, **settings):
    s = SimpleNamespace(
        worker_poll_seconds=1, max_processing_total=2, job_lease_seconds=30, job_max_attempts=3
    )
    for k, v in settings.items():
        setattr(s, k, v)
    return runner.Worker(s, handler=handler)


async def test_success_chains_analysis_after_transcription(rec) -> None:
    async def ok(j, beat):
        await beat()

    await worker(ok).execute(job())
    assert ("heartbeat", 7) in rec.calls and ("complete", 7) in rec.calls
    assert ("enqueue", queue.ANALYZE) in rec.calls


async def test_transient_failure_retries_then_fails(rec) -> None:
    async def busy(j, beat):
        raise StageFailed("analyzing", "E-AI-02", "provider 503")

    await worker(busy).execute(job(queue.ANALYZE, attempts=1))
    assert rec.calls[-1][0] == "retry" and rec.calls[-1][1] == "E-AI-02"
    rec.calls.clear()
    await worker(busy).execute(job(queue.ANALYZE, attempts=3))
    names = [c[0] for c in rec.calls]
    assert (
        "fail" in names
        and ("track", "processing_failed", {"stage": "analyzing", "error_code": "E-AI-02"})
        in rec.calls
    )


async def test_crash_maps_to_a_safe_code_without_the_message(rec, caplog) -> None:
    async def boom(j, beat):
        raise ValueError("secret transcript text")

    await worker(boom).execute(job(queue.TRANSCRIBE, attempts=3))  # out of retries
    assert (
        "set",
        {"status": "failed", "error_stage": "transcribing", "error_code": "E-STT-01"},
    ) in rec.calls
    assert "secret transcript text" not in caplog.text
    try:
        raise ValueError("secret")
    except ValueError as exc:
        site = runner.crash_site(exc)
    assert "test_worker_units.py" in site and "secret" not in site


async def test_run_stage_skips_finished_or_deleted_meetings(rec, monkeypatch) -> None:
    called = []

    async def fake_analyze(mid):
        called.append("analyze")

    monkeypatch.setattr(runner, "analyze", fake_analyze)
    rec.status = None
    await runner.run_stage(job(queue.ANALYZE), None)
    rec.status = "completed"
    await runner.run_stage(job(queue.ANALYZE), None)
    await runner.run_stage(job(queue.TRANSCRIBE), None)
    assert called == []
    rec.status = "analyzing"
    await runner.run_stage(job(queue.ANALYZE), None)
    assert called == ["analyze"]
    assert runner.backoff(1).total_seconds() == 30 and runner.backoff(9).total_seconds() == 600
