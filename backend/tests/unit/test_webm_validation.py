"""ING-08 (test-first): browser recordings arrive as WebM (Chrome, Firefox: Opus in WebM/Matroska).
They are accepted only when extension, MIME type and the EBML signature agree."""

import pytest

from app.core.errors import AppError
from app.services.file_validation import check_audio_upload, sniff_audio, validate_audio

EBML = b"\x1a\x45\xdf\xa3" + b"\x00" * 60


def test_webm_signature_is_recognised() -> None:
    assert sniff_audio(EBML) == "webm"
    assert sniff_audio(b"\x1a\x45\xdf") is None


@pytest.mark.parametrize("mime", ["audio/webm", "audio/webm;codecs=opus", "video/webm"])
def test_webm_accepted_with_matching_type(mime: str) -> None:
    assert validate_audio("recording.webm", mime, EBML, max_mb=50) == "webm"
    assert check_audio_upload("recording.webm", mime, 1000, max_mb=50) == "webm"


def test_webm_mismatches_are_refused() -> None:
    with pytest.raises(AppError) as exc:
        validate_audio("recording.webm", "audio/mpeg", EBML, max_mb=50)
    assert exc.value.code == "E-UPL-01"
    with pytest.raises(AppError) as exc:
        validate_audio("recording.webm", "audio/webm", b"ID3" + b"\x00" * 60, max_mb=50)
    assert exc.value.code == "E-UPL-04"
    with pytest.raises(AppError) as exc:
        validate_audio("song.mp3", "audio/mpeg", EBML, max_mb=50)
    assert exc.value.code == "E-UPL-04"
