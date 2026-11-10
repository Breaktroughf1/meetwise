"""Read, status, transcript, retry and delete endpoints (D-09), incl. cross-user checks."""

import uuid
from datetime import date

import pytest
from sqlalchemy import select, text, update

from app.core.db import service_session
from app.models import Meeting
from app.services.processing import process_meeting
from app.services.providers.fake import DEMO_TRANSCRIPT
from tests.integration.conftest import active_jobs, finish_jobs

pytestmark = pytest.mark.asyncio
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 200


async def create(api, headers, **extra) -> str:
    data = {
        "title": "Capstone sprint planning",
        "meeting_date": date.today().isoformat(),
        "source_type": "pasted_text",
        "consent": "true",
        "participants": ["Priya", "Ravi", "Anita"],
        "text": DEMO_TRANSCRIPT.read_text(),
    }
    data.update(extra)
    res = await api.post("/api/meetings", data=data, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_full_flow_list_detail_status_transcript(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await create(api, h)
    await process_meeting(uuid.UUID(mid))  # fake providers (conftest env)

    status = (await api.get(f"/api/meetings/{mid}/status", headers=h)).json()
    assert status == {
        "status": "completed",
        "stage": None,
        "error_code": None,
        "error_message": None,
        "progress": 100,
        "attempts": 0,
    }

    listing = (await api.get("/api/meetings", headers=h)).json()["items"]
    assert [m["id"] for m in listing] == [mid]
    assert listing[0]["open_tasks"] == 4

    detail = (await api.get(f"/api/meetings/{mid}", headers=h)).json()
    assert detail["analysis"]["prompt_version"] == "analysis-v1.1"
    assert len(detail["decisions"]) == 4 and len(detail["action_items"]) == 4
    spec = next(i for i in detail["action_items"] if i["owner"] == "Ravi" and i["due_date"])
    assert spec["evidence"] and spec["segment_idx"] is not None

    transcript = (await api.get(f"/api/meetings/{mid}/transcript", headers=h)).json()
    assert transcript["segments"][0]["idx"] == 0
    assert any(s["speaker"] == "Ravi" for s in transcript["segments"])


async def test_other_user_gets_404_everywhere(api, two_users, auth_header) -> None:  # TC-02
    a, b = two_users
    mid = await create(api, auth_header(a))
    hb = auth_header(b)
    assert (await api.get("/api/meetings", headers=hb)).json()["items"] == []
    for method, path in [
        ("GET", f"/api/meetings/{mid}"),
        ("GET", f"/api/meetings/{mid}/status"),
        ("GET", f"/api/meetings/{mid}/transcript"),
        ("POST", f"/api/meetings/{mid}/retry"),
        ("DELETE", f"/api/meetings/{mid}"),
    ]:
        res = await api.request(method, path, headers=hb)
        assert res.status_code == 404, (method, path)
        assert res.json()["error"]["code"] == "E-GEN-02"
    # Unknown IDs look exactly the same.
    assert (await api.get(f"/api/meetings/{uuid.uuid4()}", headers=hb)).status_code == 404
    # A's meeting still exists.
    assert (await api.get(f"/api/meetings/{mid}", headers=auth_header(a))).status_code == 200


async def test_retry_only_when_failed_and_at_most_three_times(api, two_users, auth_header):
    a, _ = two_users
    h = auth_header(a)
    mid = await create(api, h)
    res = await api.post(f"/api/meetings/{mid}/retry", headers=h)
    assert res.status_code == 409 and res.json()["error"]["code"] == "E-GEN-04"

    await finish_jobs(mid)  # the upload's job ran (and failed)
    async with service_session() as s:
        await s.execute(
            update(Meeting)
            .where(Meeting.id == uuid.UUID(mid))
            .values(status="failed", error_stage="analyzing", error_code="E-AI-02")
        )
    failed = (await api.get(f"/api/meetings/{mid}", headers=h)).json()
    assert failed["error_message"] == "The AI service is busy. We'll retry automatically."

    res = await api.post(f"/api/meetings/{mid}/retry", headers=h)
    assert res.status_code == 202
    assert res.json()["status"] == "analyzing" and res.json()["attempts"] == 1
    assert await active_jobs(mid) == [("analyze", "queued")]
    await process_meeting(uuid.UUID(mid))
    assert (await api.get(f"/api/meetings/{mid}/status", headers=h)).json()["status"] == (
        "completed"
    )

    async with service_session() as s:
        await s.execute(
            update(Meeting)
            .where(Meeting.id == uuid.UUID(mid))
            .values(status="failed", error_stage="analyzing", attempts=3)
        )
    assert (await api.post(f"/api/meetings/{mid}/retry", headers=h)).status_code == 409


async def test_retry_after_transcription_failure_restarts_transcription(
    api, two_users, auth_header
) -> None:
    a, _ = two_users
    h = auth_header(a)
    res = await api.post(
        "/api/meetings",
        headers=h,
        data={
            "title": "Audio",
            "meeting_date": date.today().isoformat(),
            "source_type": "audio",
            "consent": "true",
        },
        files={"file": ("a.mp3", MP3, "audio/mpeg")},
    )
    mid = res.json()["id"]
    async with service_session() as s:
        await s.execute(
            update(Meeting)
            .where(Meeting.id == uuid.UUID(mid))
            .values(status="failed", error_stage="transcribing", error_code="E-STT-01")
        )
    res = await api.post(f"/api/meetings/{mid}/retry", headers=h)
    assert res.json()["status"] == "uploaded"


async def test_delete_removes_rows_storage_and_logs_without_content(
    api, storage, two_users, auth_header
) -> None:  # TC-28
    a, _ = two_users
    h = auth_header(a)
    res = await api.post(
        "/api/meetings",
        headers=h,
        data={
            "title": "Audio",
            "meeting_date": date.today().isoformat(),
            "source_type": "audio",
            "consent": "true",
        },
        files={"file": ("a.mp3", MP3, "audio/mpeg")},
    )
    mid = res.json()["id"]
    await process_meeting(uuid.UUID(mid), storage=storage)
    assert storage.objects

    res = await api.delete(f"/api/meetings/{mid}", headers=h)
    assert res.status_code == 204
    assert storage.objects == {}
    async with service_session() as s:
        assert (
            await s.execute(select(Meeting).where(Meeting.id == uuid.UUID(mid)))
        ).first() is None
        for table in ("transcript_segments", "analyses", "decisions", "action_items"):
            n = (
                await s.execute(
                    text(f"select count(*) from {table} where meeting_id = :m"),  # noqa: S608
                    {"m": mid},
                )
            ).scalar_one()
            assert n == 0, table
        log = (
            await s.execute(text("select * from deletion_log where meeting_id = :m"), {"m": mid})
        ).one()
        assert log.user_id == a and log.reason == "user_delete"
    assert (await api.get(f"/api/meetings/{mid}", headers=h)).status_code == 404


async def test_search_by_title_and_date_range(api, two_users, auth_header) -> None:  # T-18
    a, b = two_users
    h = auth_header(a)
    today = date.today()
    for title, when in (
        ("Sprint planning", today),
        ("Retro 100% done", today),
        ("Budget review", date(2026, 1, 15)),
    ):
        res = await api.post(
            "/api/meetings",
            headers=h,
            data={
                "title": title,
                "meeting_date": when.isoformat(),
                "source_type": "pasted_text",
                "consent": "true",
                "text": "Priya: hello",
            },
        )
        assert res.status_code == 201
    titles = lambda r: [m["title"] for m in r.json()["items"]]  # noqa: E731
    assert titles(await api.get("/api/meetings?q=PLAN", headers=h)) == ["Sprint planning"]
    assert titles(await api.get("/api/meetings?q=100%25", headers=h)) == ["Retro 100% done"]
    assert len(titles(await api.get("/api/meetings?q=%25", headers=h))) == 1  # % is literal
    assert titles(await api.get("/api/meetings?q=_", headers=h)) == []  # _ is literal
    assert titles(await api.get("/api/meetings?to=2026-06-30", headers=h)) == ["Budget review"]
    got = titles(await api.get(f"/api/meetings?from={today.isoformat()}", headers=h))
    assert sorted(got) == ["Retro 100% done", "Sprint planning"]
    assert (await api.get("/api/meetings?q=" + "x" * 101, headers=h)).status_code == 422
    assert titles(await api.get("/api/meetings?q=Sprint", headers=auth_header(b))) == []


async def test_concurrent_retries_start_processing_once(api, two_users, auth_header) -> None:
    import asyncio

    a, _ = two_users
    h = auth_header(a)
    mid = await create(api, h)
    await finish_jobs(mid)
    async with service_session() as s:
        await s.execute(
            update(Meeting)
            .where(Meeting.id == uuid.UUID(mid))
            .values(status="failed", error_stage="analyzing", error_code="E-AI-02")
        )
    results = await asyncio.gather(
        *[api.post(f"/api/meetings/{mid}/retry", headers=h) for _ in range(5)]
    )
    codes = sorted(r.status_code for r in results)
    assert codes == [202, 409, 409, 409, 409]
    assert await active_jobs(mid) == [("analyze", "queued")]  # exactly one new job
    async with service_session() as s:
        attempts = (
            await s.execute(select(Meeting.attempts).where(Meeting.id == uuid.UUID(mid)))
        ).scalar_one()
    assert attempts == 1
