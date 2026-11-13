"""DD-02 / ADR-003: signed direct-to-storage audio uploads (request → upload → finalise)."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select, text, update

from app.core.db import service_session
from app.models import Meeting
from app.services.drafts import DRAFT_TTL, purge_stale_drafts
from tests.integration.conftest import active_jobs
from tests.integration.test_create_meeting import MP3

pytestmark = pytest.mark.asyncio


def ticket_body(**overrides):
    body = {
        "title": "Capstone sprint planning",
        "meeting_date": date.today().isoformat(),
        "consent": True,
        "participants": ["Priya", "Ravi"],
        "terms": ["Supabase"],
        "filename": "demo.mp3",
        "content_type": "audio/mpeg",
        "size_bytes": len(MP3),
    }
    return {**body, **overrides}


async def get_meeting(mid) -> Meeting | None:
    async with service_session() as s:
        return (await s.execute(select(Meeting).where(Meeting.id == mid))).scalar_one_or_none()


async def request(api, headers, **overrides):
    return await api.post("/api/meetings/uploads", json=ticket_body(**overrides), headers=headers)


async def test_full_direct_upload_flow(api, storage, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    res = await request(api, h)
    assert res.status_code == 201, res.text
    ticket = res.json()
    mid = ticket["id"]
    draft = await get_meeting(mid)
    assert draft.status == "draft" and draft.file_path.startswith(f"{a}/{mid}/")  # BR-03
    assert draft.vocabulary == ["Supabase"] and draft.participants == ["Priya", "Ravi"]
    assert ticket["upload_url"].endswith(
        f"/object/upload/sign/meeting-audio/{draft.file_path}?token=memory"
    )
    assert ticket["expires_in"] == 7200
    # Drafts are invisible until finalised.
    assert all(m["id"] != mid for m in (await api.get("/api/meetings", headers=h)).json()["items"])
    assert (await api.get("/api/dashboard", headers=h)).json()["meetings"] == 0

    # Finalising before anything was uploaded is refused.
    early = await api.post(f"/api/meetings/{mid}/finalize", headers=h)
    assert early.status_code == 409 and early.json()["error"]["code"] == "E-GEN-04"

    await storage.upload(draft.file_path, MP3, "audio/mpeg")  # the browser's PUT
    done = await api.post(f"/api/meetings/{mid}/finalize", headers=h)
    assert done.status_code == 200, done.text
    assert done.json() == {"id": mid, "status": "uploaded"}
    assert (await get_meeting(mid)).status == "uploaded"
    assert await active_jobs(mid) == [("transcribe", "queued")]
    assert any(m["id"] == mid for m in (await api.get("/api/meetings", headers=h)).json()["items"])

    again = await api.post(f"/api/meetings/{mid}/finalize", headers=h)
    assert again.status_code == 409  # not a draft any more


@pytest.mark.parametrize(
    ("overrides", "code", "status"),
    [
        ({"filename": "notes.pdf", "content_type": "application/pdf"}, "E-UPL-01", 415),
        ({"size_bytes": 26 * 1024 * 1024}, "E-UPL-02", 413),
        ({"size_bytes": 0}, "E-UPL-04", 400),
        ({"consent": False}, "E-GEN-03", 422),
        ({"terms": ["x" * 51]}, "E-GEN-03", 422),
        ({"meeting_date": (date.today() + timedelta(days=3)).isoformat()}, "E-GEN-03", 422),
    ],
)
async def test_bad_requests_create_nothing(
    api, storage, two_users, auth_header, overrides, code, status
):
    a, _ = two_users
    res = await request(api, auth_header(a), **overrides)
    assert res.status_code == status and res.json()["error"]["code"] == code
    assert storage.upload_urls == []
    async with service_session() as s:
        n = (
            await s.execute(text("select count(*) from meetings where user_id = :u"), {"u": a})
        ).scalar()
    assert n == 0


async def test_finalise_rejects_bad_bytes_and_removes_everything(
    api, storage, two_users, auth_header
):
    a, _ = two_users
    h = auth_header(a)
    mid = (await request(api, h)).json()["id"]
    path = (await get_meeting(mid)).file_path
    await storage.upload(path, b"%PDF-1.7 not audio", "audio/mpeg")  # declared mp3, is a PDF
    res = await api.post(f"/api/meetings/{mid}/finalize", headers=h)
    assert res.status_code == 400 and res.json()["error"]["code"] == "E-UPL-04"
    assert path not in storage.objects
    assert await get_meeting(mid) is None


async def test_other_users_cannot_finalise(api, storage, two_users, auth_header) -> None:
    a, b = two_users
    mid = (await request(api, auth_header(a))).json()["id"]
    await storage.upload((await get_meeting(mid)).file_path, MP3, "audio/mpeg")
    res = await api.post(f"/api/meetings/{mid}/finalize", headers=auth_header(b))
    assert res.status_code == 404
    assert (await get_meeting(mid)).status == "draft"


async def test_stale_drafts_are_purged_with_their_objects(api, storage, two_users, auth_header):
    a, _ = two_users
    h = auth_header(a)
    old = (await request(api, h)).json()["id"]
    fresh = (await request(api, h)).json()["id"]
    old_path = (await get_meeting(old)).file_path
    await storage.upload(old_path, MP3, "audio/mpeg")  # uploaded but never finalised
    async with service_session() as s:
        await s.execute(
            update(Meeting)
            .where(Meeting.id == uuid.UUID(old))
            .values(created_at=datetime.now(UTC) - DRAFT_TTL - timedelta(minutes=1))
        )
    assert await purge_stale_drafts(storage) == 1
    assert await get_meeting(old) is None and old_path not in storage.objects
    assert (await get_meeting(fresh)).status == "draft"
