"""Upload validation (BR-01, BR-02; TC-06, TC-07, TC-08). Written before the implementation."""

import pytest

from app.core.errors import AppError
from app.services.file_validation import validate_audio, validate_text, validate_transcript_file

MB = 1024 * 1024
MP3_ID3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
MP3_SYNC = b"\xff\xfb\x90\x64" + b"\x00" * 100
WAV = b"RIFF\x24\x08\x00\x00WAVEfmt " + b"\x00" * 100
M4A = b"\x00\x00\x00\x20ftypM4A \x00\x00\x02\x00" + b"\x00" * 100
PDF = b"%PDF-1.7\n" + b"\x00" * 100


def code_of(exc: pytest.ExceptionInfo[AppError]) -> str:
    return exc.value.code


@pytest.mark.parametrize(
    ("name", "mime", "data", "ext"),
    [
        ("talk.mp3", "audio/mpeg", MP3_ID3, "mp3"),
        ("talk.MP3", "audio/mpeg", MP3_SYNC, "mp3"),
        ("talk.wav", "audio/wav", WAV, "wav"),
        ("talk.wav", "audio/x-wav", WAV, "wav"),
        ("talk.m4a", "audio/mp4", M4A, "m4a"),
        ("talk.m4a", "audio/x-m4a", M4A, "m4a"),
    ],
)
def test_valid_audio_is_accepted(name: str, mime: str, data: bytes, ext: str) -> None:  # TC-05
    assert validate_audio(name, mime, data, max_mb=25) == ext


def test_pdf_renamed_to_mp3_is_rejected_as_unreadable() -> None:  # TC-06
    with pytest.raises(AppError) as exc:
        validate_audio("talk.mp3", "audio/mpeg", PDF, max_mb=25)
    assert code_of(exc) == "E-UPL-04"


def test_extension_and_signature_must_agree() -> None:  # BR-01
    with pytest.raises(AppError) as exc:
        validate_audio("talk.mp3", "audio/mpeg", WAV, max_mb=25)
    assert code_of(exc) == "E-UPL-04"


def test_mime_must_agree_with_extension() -> None:  # BR-01
    with pytest.raises(AppError) as exc:
        validate_audio("talk.mp3", "audio/wav", MP3_ID3, max_mb=25)
    assert code_of(exc) == "E-UPL-01"


@pytest.mark.parametrize("name", ["talk.ogg", "talk.webm", "talk.pdf", "talk", "notes.docx"])
def test_unsupported_types_are_rejected(name: str) -> None:
    with pytest.raises(AppError) as exc:
        validate_audio(name, "application/octet-stream", MP3_ID3, max_mb=25)
    assert code_of(exc) == "E-UPL-01"
    assert exc.value.status_code == 415


def test_zero_byte_file_is_rejected() -> None:  # TC-08
    with pytest.raises(AppError) as exc:
        validate_audio("talk.mp3", "audio/mpeg", b"", max_mb=25)
    assert code_of(exc) == "E-UPL-04"


def test_oversized_audio_is_rejected_with_configured_limit() -> None:  # TC-07
    data = MP3_ID3 + b"\x00" * (25 * MB)
    with pytest.raises(AppError) as exc:
        validate_audio("talk.mp3", "audio/mpeg", data, max_mb=25)
    assert code_of(exc) == "E-UPL-02"
    assert exc.value.status_code == 413
    assert exc.value.params == {"limit": 25}


def test_txt_transcript_is_decoded() -> None:
    assert validate_transcript_file("notes.txt", "text/plain", b"Priya: hi", 1000) == ("Priya: hi")


def test_txt_with_utf8_bom_is_decoded() -> None:
    data = b"\xef\xbb\xbfRavi: ok"
    assert validate_transcript_file("notes.txt", "text/plain", data, 1000) == "Ravi: ok"


@pytest.mark.parametrize("name", ["notes.docx", "notes.vtt", "notes.srt", "notes.pdf"])
def test_non_txt_transcripts_are_cut_for_the_demo(name: str) -> None:  # DD-04
    with pytest.raises(AppError) as exc:
        validate_transcript_file(name, "application/octet-stream", b"x", 1000)
    assert code_of(exc) == "E-UPL-01"


def test_binary_txt_is_unreadable() -> None:
    with pytest.raises(AppError) as exc:
        validate_transcript_file("notes.txt", "text/plain", b"\xff\xfe\x00\x81\x00", 1000)
    assert code_of(exc) == "E-UPL-04"


def test_txt_over_2mb_is_too_large() -> None:  # BR-02
    with pytest.raises(AppError) as exc:
        validate_transcript_file("notes.txt", "text/plain", b"a" * (2 * MB + 1), 10**9)
    assert code_of(exc) == "E-UPL-02"
    assert exc.value.params == {"limit": 2}


def test_empty_txt_is_unreadable() -> None:
    with pytest.raises(AppError) as exc:
        validate_transcript_file("notes.txt", "text/plain", b"  \n ", 1000)
    assert code_of(exc) == "E-UPL-04"


def test_text_over_char_limit_is_invalid() -> None:  # BR-02: 120,000 characters
    with pytest.raises(AppError) as exc:
        validate_text("a" * 101, max_chars=100)
    assert code_of(exc) == "E-GEN-03"
    assert exc.value.fields == ["text"]


def test_blank_pasted_text_is_invalid() -> None:
    with pytest.raises(AppError) as exc:
        validate_text("   ", max_chars=100)
    assert exc.value.fields == ["text"]
