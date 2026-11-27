"""GET /api/meetings/{id}/media: owner/member playback with Range support; others get 404."""

from datetime import date

import pytest

pytestmark = pytest.mark.asyncio

MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + bytes(range(256)) * 4  # 1034 bytes


async def audio_meeting(api, h) -> str:
    res = await api.post(
        "/api/meetings",
        headers=h,
        data={
            "title": "Playback",
            "meeting_date": date.today().isoformat(),
            "source_type": "audio",
            "consent": "true",
        },
        files={"file": ("call.mp3", MP3, "audio/mpeg")},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_owner_streams_whole_file_and_ranges(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await audio_meeting(api, h)
    url = f"/api/meetings/{mid}/media"

    full = await api.get(url, headers=h)
    assert full.status_code == 200 and full.content == MP3
    assert full.headers["content-type"] == "audio/mpeg" and full.headers["accept-ranges"] == "bytes"

    part = await api.get(url, headers=h | {"Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == MP3[10:20]
    assert part.headers["content-range"] == f"bytes 10-19/{len(MP3)}"

    tail = await api.get(url, headers=h | {"Range": "bytes=-4"})
    assert tail.status_code == 206 and tail.content == MP3[-4:]

    past = await api.get(url, headers=h | {"Range": f"bytes={len(MP3)}-"})
    assert past.status_code == 416 and past.headers["content-range"] == f"bytes */{len(MP3)}"


async def test_other_users_and_text_meetings_get_404(api, two_users, auth_header) -> None:
    a, b = two_users
    mid = await audio_meeting(api, auth_header(a))
    assert (await api.get(f"/api/meetings/{mid}/media", headers=auth_header(b))).status_code == 404
    assert (await api.get(f"/api/meetings/{mid}/media")).status_code == 401
    text = await api.post(
        "/api/meetings",
        headers=auth_header(a),
        data={
            "title": "Notes only",
            "meeting_date": date.today().isoformat(),
            "source_type": "pasted_text",
            "consent": "true",
            "text": "Priya: hello there everyone. Ravi: hi, shall we start the meeting now?",
        },
    )
    tid = text.json()["id"]
    assert (await api.get(f"/api/meetings/{tid}/media", headers=auth_header(a))).status_code == 404
