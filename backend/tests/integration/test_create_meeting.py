"""POST /api/meetings (D-06): validation, private storage path, row creation, scheduling."""

from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.core.db import service_session
from tests.integration.conftest import active_jobs

pytestmark = pytest.mark.asyncio

MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 200
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isommp42" + b"\x00" * 200
TRANSCRIPT = "[00:01] Priya: Let's start.\nRavi: I'll send the API spec by Friday.\n"


def form(**overrides):
    data = {
        "title": "Capstone sprint planning",
        "meeting_date": date.today().isoformat(),
        "source_type": "pasted_text",
        "consent": "true",
        "participants": ["Priya", "Ravi", "Anita"],
        "text": TRANSCRIPT,
    }
    data.update(overrides)
    return {k: v for k, v in data.items() if v is not None}


async def fetch_meeting(mid: str):
    async with service_session() as s:
        return (await s.execute(text("select * from meetings where id = :id"), {"id": mid})).one()


async def test_pasted_text_creates_meeting_and_segments(api, two_users, auth_header) -> None:
    a, _ = two_users
    res = await api.post("/api/meetings", data=form(), headers=auth_header(a))
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "uploaded"
    row = await fetch_meeting(body["id"])
    assert row.user_id == a
    assert row.source_type == "pasted_text"
    assert row.participants == ["Priya", "Ravi", "Anita"]
    assert row.consent_confirmed_at is not None
    async with service_session() as s:
        segs = (
            await s.execute(
                text(
                    "select idx, start_ms, speaker from transcript_segments where meeting_id = :id"
                    " order by idx"
                ),
                {"id": body["id"]},
            )
        ).all()
    assert [tuple(r) for r in segs] == [(0, 1000, "Priya"), (1, None, "Ravi")]
    assert await active_jobs(body["id"]) == [("analyze", "queued")]  # durable queue (T-08)


async def test_audio_is_stored_under_user_prefix(api, storage, two_users, auth_header) -> None:
    a, _ = two_users
    res = await api.post(
        "/api/meetings",
        data=form(source_type="audio", text=None),
        files={"file": ("demo.mp3", MP3, "audio/mpeg")},
        headers=auth_header(a),
    )
    assert res.status_code == 201, res.text
    mid = res.json()["id"]
    row = await fetch_meeting(mid)
    assert row.file_path.startswith(f"{a}/{mid}/") and row.file_path.endswith(".mp3")  # BR-03
    assert row.original_filename == "demo.mp3"
    assert row.status == "uploaded"
    assert list(storage.objects) == [row.file_path]
    assert await active_jobs(mid) == [("transcribe", "queued")]


async def test_video_file_upload(api, storage, two_users, auth_header) -> None:
    a, _ = two_users
    res = await api.post(
        "/api/meetings",
        data=form(source_type="video", text=None),
        files={"file": ("demo.mp4", MP4, "video/mp4")},
        headers=auth_header(a),
    )
    assert res.status_code == 201, res.text
    mid = res.json()["id"]
    row = await fetch_meeting(mid)
    assert row.file_path.startswith(f"{a}/{mid}/") and row.file_path.endswith(".mp4")
    assert row.source_type == "video"
    assert row.original_filename == "demo.mp4"
    assert row.status == "uploaded"
    assert await active_jobs(mid) == [("transcribe", "queued")]


async def test_txt_file_upload(api, two_users, auth_header) -> None:
    a, _ = two_users
    res = await api.post(
        "/api/meetings",
        data=form(source_type="transcript_file", text=None),
        files={"file": ("notes.txt", TRANSCRIPT.encode(), "text/plain")},
        headers=auth_header(a),
    )
    assert res.status_code == 201, res.text
    assert (await fetch_meeting(res.json()["id"])).source_type == "transcript_file"


async def test_consent_is_required(api, two_users, auth_header) -> None:  # TC-09 server side
    a, _ = two_users
    res = await api.post("/api/meetings", data=form(consent="false"), headers=auth_header(a))
    assert res.status_code == 422
    assert res.json()["error"] == {
        "code": "E-GEN-03",
        "message": "Some details are missing or invalid. Check them and try again.",
        "request_id": res.headers["X-Request-ID"],
        "fields": ["consent"],
    }


async def test_meeting_date_more_than_one_day_ahead_is_rejected(api, two_users, auth_header):
    a, _ = two_users
    future = (date.today() + timedelta(days=3)).isoformat()
    res = await api.post("/api/meetings", data=form(meeting_date=future), headers=auth_header(a))
    assert res.status_code == 422
    assert res.json()["error"]["fields"] == ["meeting_date"]


async def test_fake_mp3_is_rejected_and_nothing_is_saved(api, storage, two_users, auth_header):
    a, _ = two_users
    res = await api.post(
        "/api/meetings",
        data=form(source_type="audio", text=None),
        files={"file": ("demo.mp3", b"%PDF-1.7 not audio", "audio/mpeg")},
        headers=auth_header(a),
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "E-UPL-04"  # TC-06
    assert storage.objects == {}
    async with service_session() as s:
        count = (
            await s.execute(text("select count(*) from meetings where user_id = :u"), {"u": a})
        ).scalar_one()
    assert count == 0
    async with service_session() as s:
        jobs_for_user = (
            await s.execute(
                text(
                    "select count(*) from jobs j join meetings m on m.id = j.meeting_id"
                    " where m.user_id = :u"
                ),
                {"u": a},
            )
        ).scalar_one()
    assert jobs_for_user == 0


async def test_requires_authentication(api) -> None:
    res = await api.post("/api/meetings", data=form())
    assert res.status_code == 401


async def test_vtt_upload_keeps_timestamps(api, two_users, auth_header) -> None:  # TC-11
    a, _ = two_users
    vtt = (
        b"WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Priya>Let's start.\n\n"
        b"00:01:05.000 --> 00:01:07.000\n<v Ravi>Spec by Friday.\n"
    )
    res = await api.post(
        "/api/meetings",
        data=form(source_type="transcript_file", text=None),
        files={"file": ("call.vtt", vtt, "text/vtt")},
        headers=auth_header(a),
    )
    assert res.status_code == 201, res.text
    async with service_session() as s:
        rows = (
            await s.execute(
                text(
                    "select start_ms, end_ms, speaker from transcript_segments"
                    " where meeting_id = :m order by idx"
                ),
                {"m": res.json()["id"]},
            )
        ).all()
    assert [tuple(r) for r in rows] == [(1000, 3000, "Priya"), (65000, 67000, "Ravi")]


async def test_over_long_recording_is_refused_at_upload(api, storage, two_users, auth_header):
    import io
    import wave

    from app.core.config import get_settings

    limit = get_settings().max_audio_min  # backend/.env may override the default (60)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(4000)
        w.writeframes(b"\x80" * (4000 * (limit + 1) * 60))  # 1 byte per sample: ~14.6 MB at 60
    a, _ = two_users
    res = await api.post(
        "/api/meetings",
        data=form(source_type="audio", text=None),
        files={"file": ("long.wav", buf.getvalue(), "audio/wav")},
        headers=auth_header(a),
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "E-UPL-03"
    assert res.json()["error"]["message"] == f"Recordings can be up to {limit} minutes."
    assert storage.objects == {}


@pytest.fixture
def scanner(monkeypatch):
    """RR-5: malware scanning switched on, with the clamd call replaced by a recorder."""
    from app.api import meetings as meetings_api
    from app.core.config import get_settings

    calls: list[bytes] = []
    verdict: dict[str, object] = {"result": None}

    async def fake_scan(data: bytes, **_kw):
        calls.append(data)
        if isinstance(verdict["result"], Exception):
            raise verdict["result"]
        return verdict["result"]

    monkeypatch.setenv("MALWARE_SCAN_ENABLED", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(meetings_api, "scan_bytes", fake_scan)
    yield calls, verdict
    monkeypatch.delenv("MALWARE_SCAN_ENABLED")
    get_settings.cache_clear()


async def test_infected_upload_is_blocked_and_not_stored(
    api, storage, two_users, auth_header, scanner
):
    from app.services.malware_scan import ScanUnavailable

    calls, verdict = scanner
    a, _ = two_users
    upload = {"file": ("demo.mp3", MP3, "audio/mpeg")}
    verdict["result"] = "Eicar-Signature"
    res = await api.post(
        "/api/meetings",
        data=form(source_type="audio", text=None),
        files=upload,
        headers=auth_header(a),
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "E-UPL-06"
    assert calls == [MP3] and storage.objects == {}

    verdict["result"] = ScanUnavailable("down")  # fail closed
    res = await api.post(
        "/api/meetings",
        data=form(source_type="transcript_file", text=None),
        files={"file": ("notes.txt", TRANSCRIPT.encode(), "text/plain")},
        headers=auth_header(a),
    )
    assert res.status_code == 503 and res.json()["error"]["code"] == "E-GEN-04"

    verdict["result"] = None  # clean file goes through
    res = await api.post(
        "/api/meetings",
        data=form(source_type="audio", text=None),
        files=upload,
        headers=auth_header(a),
    )
    assert res.status_code == 201, res.text
    async with service_session() as s:
        count = (
            await s.execute(text("select count(*) from meetings where user_id = :u"), {"u": a})
        ).scalar()
    assert count == 1  # the blocked uploads left no meeting rows


async def test_audio_meeting_stores_cleaned_names_and_terms(
    api, two_users, auth_header
) -> None:  # STT-05
    a, _ = two_users
    res = await api.post(
        "/api/meetings",
        data={
            **form(source_type="audio", text=None),
            "terms": ["Supabase", " FastAPI ", "supabase", ""],
        },
        files={"file": ("demo.mp3", MP3, "audio/mpeg")},
        headers=auth_header(a),
    )
    assert res.status_code == 201, res.text
    assert (await fetch_meeting(res.json()["id"])).vocabulary == ["Supabase", "FastAPI"]


@pytest.mark.parametrize(
    "terms",
    [["x" * 51], ["one two three four five six seven"], [f"term{i}" for i in range(51)]],
)
async def test_invalid_terms_are_refused(api, storage, two_users, auth_header, terms) -> None:
    a, _ = two_users
    res = await api.post(
        "/api/meetings",
        data={**form(source_type="audio", text=None), "terms": terms},
        files={"file": ("demo.mp3", MP3, "audio/mpeg")},
        headers=auth_header(a),
    )
    assert res.status_code == 422
    assert res.json()["error"] == {**res.json()["error"], "code": "E-GEN-03", "fields": ["terms"]}
    assert storage.objects == {}  # refused before the upload is stored


async def test_terms_are_ignored_for_transcripts(api, two_users, auth_header) -> None:
    a, _ = two_users
    res = await api.post(
        "/api/meetings", data={**form(), "terms": ["Supabase"]}, headers=auth_header(a)
    )
    assert res.status_code == 201, res.text
    assert (await fetch_meeting(res.json()["id"])).vocabulary == []
