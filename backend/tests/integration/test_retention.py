"""PRV-01 audio retention setting and the retention sweep (BR-17, TC-29)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text, update

from app.core.db import service_session
from app.models import Meeting, TranscriptSegment
from app.services.retention import purge_expired_audio
from app.services.storage import MemoryStorage, StorageError
from tests.integration.conftest import admin_session
from tests.integration.test_transcription import make_audio_meeting

pytestmark = pytest.mark.asyncio


async def processed_audio(user_id: uuid.UUID, storage: MemoryStorage, days_ago: int) -> uuid.UUID:
    mid = await make_audio_meeting(user_id, storage)
    async with service_session() as s:
        await s.execute(
            update(Meeting)
            .where(Meeting.id == mid)
            .values(status="completed", processed_at=datetime.now(UTC) - timedelta(days=days_ago))
        )
        s.add(TranscriptSegment(meeting_id=mid, idx=0, text="hello", original_text="hello"))
    return mid


async def set_retention(user_id: uuid.UUID, days: int) -> None:
    async with admin_session() as s:
        await s.execute(
            text("update profiles set audio_retention_days = :d where id = :id"),
            {"d": days, "id": user_id},
        )


async def state(mid: uuid.UUID):
    async with service_session() as s:
        m = (await s.execute(select(Meeting).where(Meeting.id == mid))).scalar_one()
        segs = (
            (await s.execute(select(TranscriptSegment).where(TranscriptSegment.meeting_id == mid)))
            .scalars()
            .all()
        )
        return m, len(segs)


async def test_seven_days_deletes_audio_on_day_eight_and_keeps_notes(two_users) -> None:
    a, b = two_users
    storage = MemoryStorage()
    await set_retention(a, 7)
    old = await processed_audio(a, storage, days_ago=8)
    recent = await processed_audio(a, storage, days_ago=6)
    await set_retention(b, -1)  # keep
    kept = await processed_audio(b, storage, days_ago=400)

    assert await purge_expired_audio(storage) == 1
    m, segments = await state(old)
    assert m.file_path is None and m.audio_deleted_at is not None and segments == 1
    assert f"{a}/{old}/a.mp3" not in storage.objects
    for mid in (recent, kept):
        m, _ = await state(mid)
        assert m.file_path is not None and m.audio_deleted_at is None
    assert await purge_expired_audio(storage) == 0  # idempotent


async def test_default_thirty_days(two_users) -> None:
    a, _ = two_users
    storage = MemoryStorage()
    eight = await processed_audio(a, storage, days_ago=8)
    old = await processed_audio(a, storage, days_ago=31)
    await purge_expired_audio(storage)
    assert (await state(eight))[0].file_path is not None
    assert (await state(old))[0].file_path is None


async def test_storage_failure_leaves_rows_for_the_next_run(two_users) -> None:
    a, _ = two_users

    class Broken(MemoryStorage):
        async def delete(self, paths):
            raise StorageError("down")

    storage = Broken()
    mid = await processed_audio(a, storage, days_ago=40)
    assert await purge_expired_audio(storage) == 0
    assert (await state(mid))[0].file_path is not None


async def test_retention_setting_on_me(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    me = (await api.get("/api/me", headers=h)).json()
    assert me["audio_retention_days"] == 30
    res = await api.patch("/api/me", json={"audio_retention_days": 7}, headers=h)
    assert res.status_code == 200 and res.json()["audio_retention_days"] == 7
    assert res.json()["display_name"] == me["display_name"]  # untouched when not sent
    for bad in (0, 14, "keep"):
        r = await api.patch("/api/me", json={"audio_retention_days": bad}, headers=h)
        assert r.status_code == 422, bad
    assert (await api.patch("/api/me", json={"audio_retention_days": -1}, headers=h)).json()[
        "audio_retention_days"
    ] == -1
