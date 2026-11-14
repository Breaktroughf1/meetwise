"""OPS-02 / BR-18 monthly audio-minute cap (E-UPL-05)."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import insert

from app.core.db import service_session
from app.models import Meeting
from app.services.usage import month_window
from tests.integration.test_meeting_endpoints import MP3

pytestmark = pytest.mark.asyncio


async def used_up(user_id: uuid.UUID, minutes: int) -> None:
    async with service_session() as s:
        await s.execute(
            insert(Meeting).values(
                id=uuid.uuid4(),
                user_id=user_id,
                title="Earlier",
                meeting_date=date.today(),
                source_type="audio",
                status="completed",
                duration_seconds=minutes * 60,
                consent_confirmed_at=datetime.now(UTC),
            )
        )


def audio_form() -> dict:
    return {
        "title": "Audio",
        "meeting_date": date.today().isoformat(),
        "source_type": "audio",
        "consent": "true",
    }


async def test_cap_reached_refuses_audio_but_not_transcripts(api, two_users, auth_header) -> None:
    a, b = two_users
    await used_up(a, 300)
    res = await api.post(
        "/api/meetings",
        data=audio_form(),
        files={"file": ("a.mp3", MP3, "audio/mpeg")},
        headers=auth_header(a),
    )
    assert res.status_code == 429 and res.json()["error"]["code"] == "E-UPL-05"
    assert res.json()["error"]["message"].startswith(
        "You've used this month's processing minutes. They reset on 1 "
    )

    direct = await api.post(
        "/api/meetings/uploads",
        json={
            "title": "A",
            "meeting_date": date.today().isoformat(),
            "consent": True,
            "filename": "a.mp3",
            "content_type": "audio/mpeg",
            "size_bytes": 1000,
        },
        headers=auth_header(a),
    )
    assert direct.status_code == 429 and direct.json()["error"]["code"] == "E-UPL-05"

    # Transcripts and pasted text do not use audio minutes; other users have their own cap.
    text = await api.post(
        "/api/meetings",
        data={
            "title": "Notes",
            "meeting_date": date.today().isoformat(),
            "source_type": "pasted_text",
            "consent": "true",
            "text": "Priya: hello there. " * 30,
        },
        headers=auth_header(a),
    )
    assert text.status_code == 201
    ok = await api.post(
        "/api/meetings",
        data=audio_form(),
        files={"file": ("a.mp3", MP3, "audio/mpeg")},
        headers=auth_header(b),
    )
    assert ok.status_code == 201


async def test_under_the_cap_is_allowed(api, two_users, auth_header) -> None:
    a, _ = two_users
    await used_up(a, 299)
    res = await api.post(
        "/api/meetings",
        data=audio_form(),
        files={"file": ("a.mp3", MP3, "audio/mpeg")},
        headers=auth_header(a),
    )
    assert res.status_code == 201


def test_month_window_rolls_over_the_year() -> None:
    start, reset = month_window(date(2026, 12, 31))
    assert reset == date(2027, 1, 1)
    assert start.isoformat() == "2026-11-30T18:30:00+00:00"  # 1 Dec 00:00 IST
    assert month_window(date(2026, 2, 10))[1] == date(2026, 3, 1)
