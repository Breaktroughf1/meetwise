"""The owner's test kit (test-kit/, TEST-PLAN.md) run through the real upload checks, parsers and
pipeline. Speech-to-text and the LLM are the fake providers here (no GPU in CI): real-model
behaviour is checked with ./meetwise check-stt / check-ai on the GPU machine."""

import uuid
from datetime import date
from pathlib import Path

import pytest

from app.services.processing import process_meeting

pytestmark = pytest.mark.asyncio

KIT = Path(__file__).resolve().parents[3] / "test-kit"
if not KIT.is_dir():  # pragma: no cover - the kit lives in the repository root
    pytest.skip("test-kit/ not present", allow_module_level=True)

MEDIA = {
    "01-sprint-planning.mp3": ("audio", "audio/mpeg"),
    "02-executive-brief.wav": ("audio", "audio/wav"),
    "03-one-on-one.m4a": ("audio", "audio/mp4"),
    "04-sales-discovery.mp4": ("video", "video/mp4"),
    "05-architecture-review.webm": ("video", "video/webm"),
}
# Durations from TEST-PLAN.md (seconds); containers without a duration header report None.
DURATIONS = {"01-sprint-planning.mp3": 79, "02-executive-brief.wav": 31, "03-one-on-one.m4a": 34}


def form(source_type: str, **extra) -> dict:
    return {
        "title": "Test kit",
        "meeting_date": date(2026, 11, 22).isoformat(),
        "source_type": source_type,
        "consent": "true",
        "participants": ["Priya", "Ravi", "Anita"],
    } | extra


async def post_file(api, h, name: str, source_type: str, content_type: str):
    return await api.post(
        "/api/meetings",
        headers=h,
        data=form(source_type),
        files={"file": (name, (KIT / name).read_bytes(), content_type)},
    )


async def detail(api, h, mid: str) -> dict:
    return (await api.get(f"/api/meetings/{mid}", headers=h)).json()


async def transcript(api, h, mid: str) -> list[dict]:
    return (await api.get(f"/api/meetings/{mid}/transcript", headers=h)).json()["segments"]


@pytest.mark.parametrize("name", list(MEDIA))
async def test_media_files_upload_and_complete(api, storage, two_users, auth_header, name) -> None:
    """Suite C: audio/video pass the signature and duration checks, are stored under the user's
    prefix and run to completion."""
    a, _ = two_users
    h = auth_header(a)
    source_type, content_type = MEDIA[name]
    res = await post_file(api, h, name, source_type, content_type)
    assert res.status_code == 201, res.text
    mid = res.json()["id"]
    m = await detail(api, h, mid)
    assert m["source_type"] == source_type and m["original_filename"] == name
    if name in DURATIONS:
        assert abs((m["duration_seconds"] or 0) - DURATIONS[name]) <= 1
    assert all(key.startswith(f"{a}/{mid}/") for key in storage.objects)  # BR-03
    await process_meeting(uuid.UUID(mid), storage=storage)
    done = await detail(api, h, mid)
    assert done["status"] == "completed" and done["action_items"]


async def test_txt_transcript_keeps_timestamps(api, two_users, auth_header) -> None:  # B1
    a, _ = two_users
    h = auth_header(a)
    res = await post_file(api, h, "06-series-sync-part1.txt", "transcript_file", "text/plain")
    assert res.status_code == 201, res.text
    mid = res.json()["id"]
    segs = await transcript(api, h, mid)
    assert len(segs) == 9 and all(s["start_ms"] is not None for s in segs)
    await process_meeting(uuid.UUID(mid))
    assert (await detail(api, h, mid))["status"] == "completed"


async def test_vtt_keeps_cue_timestamps(api, two_users, auth_header) -> None:  # B2
    a, _ = two_users
    h = auth_header(a)
    res = await post_file(api, h, "07-series-sync-part2.vtt", "transcript_file", "text/vtt")
    assert res.status_code == 201, res.text
    segs = await transcript(api, h, res.json()["id"])
    assert len(segs) == 7
    starts = [s["start_ms"] for s in segs]
    assert starts[:3] == [0, 10_000, 22_000] and starts == sorted(starts)


async def test_srt_is_parsed(api, two_users, auth_header) -> None:  # B3
    a, _ = two_users
    h = auth_header(a)
    res = await post_file(
        api, h, "08-client-onboarding.srt", "transcript_file", "application/x-subrip"
    )
    assert res.status_code == 201, res.text
    segs = await transcript(api, h, res.json()["id"])
    assert len(segs) == 7 and all(s["start_ms"] is not None for s in segs)


async def test_docx_includes_table_text(api, two_users, auth_header) -> None:  # B4
    a, _ = two_users
    h = auth_header(a)
    res = await post_file(
        api,
        h,
        "09-board-quarterly-review.docx",
        "transcript_file",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert res.status_code == 201, res.text
    segs = await transcript(api, h, res.json()["id"])
    text = " ".join(s["text"] for s in segs)
    assert len(segs) == 11
    assert "ARR Growth" in text and "38 percent" in text


async def test_paste_text(api, two_users, auth_header) -> None:  # B5
    a, _ = two_users
    h = auth_header(a)
    res = await api.post(
        "/api/meetings",
        headers=h,
        data=form("pasted_text", text=(KIT / "10-paste-text-sample.txt").read_text()),
    )
    assert res.status_code == 201, res.text
    mid = res.json()["id"]
    await process_meeting(uuid.UUID(mid))
    assert (await detail(api, h, mid))["status"] == "completed"


@pytest.mark.parametrize(
    ("name", "source_type", "content_type", "status", "code"),
    [
        ("11-fake-disguised-pdf.mp3", "audio", "audio/mpeg", 400, "E-UPL-04"),
        ("12-empty-corrupted.mp4", "video", "video/mp4", 400, "E-UPL-04"),
        ("13-unsupported-format.zip", "audio", "application/zip", 415, "E-UPL-01"),
    ],
)
async def test_bad_files_are_refused(
    api, storage, two_users, auth_header, name, source_type, content_type, status, code
) -> None:  # G1
    a, _ = two_users
    res = await post_file(api, auth_header(a), name, source_type, content_type)
    assert res.status_code == status, res.text
    assert res.json()["error"]["code"] == code
    assert not storage.objects  # nothing stored for a refused file


async def test_too_short_transcript_fails_with_e_ai_03(api, two_users, auth_header) -> None:  # G1
    a, _ = two_users
    h = auth_header(a)
    res = await post_file(api, h, "14-too-short-transcript.txt", "transcript_file", "text/plain")
    assert res.status_code == 201, res.text
    mid = res.json()["id"]
    await process_meeting(uuid.UUID(mid))
    failed = await detail(api, h, mid)
    assert failed["status"] == "failed" and failed["error_code"] == "E-AI-03"


async def test_silence_only_wav_is_accepted_for_transcription(
    api, storage, two_users, auth_header
) -> None:
    """15: a valid WAV; E-STT-03 (no speech) needs the real model and is covered by
    test_processing's empty-transcript case and ./meetwise check-stt on the GPU machine."""
    a, _ = two_users
    res = await post_file(api, auth_header(a), "15-silence-only.wav", "audio", "audio/wav")
    assert res.status_code == 201, res.text
