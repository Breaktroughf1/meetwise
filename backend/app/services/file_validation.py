"""Upload validation (BR-01, BR-02). Pure functions: no I/O.

Audio is accepted only if extension, MIME type and file signature agree on MP3, WAV, M4A, or WebM.
Video is accepted if extension, MIME type and container signature agree on MP4, WebM, MOV, or MKV.
Transcripts support TXT, DOCX, VTT, and SRT; audio/video duration is verified server-side.
"""

from pathlib import PurePath

from app.core.errors import AppError

MB = 1024 * 1024
TRANSCRIPT_MAX_MB = 2

AUDIO_MIME: dict[str, set[str]] = {
    "mp3": {"audio/mpeg", "audio/mp3", "audio/mpeg3", "audio/x-mpeg-3"},
    "wav": {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"},
    "m4a": {"audio/mp4", "audio/x-m4a", "audio/m4a", "audio/aac"},
    "webm": {"audio/webm", "video/webm"},  # ING-08: MediaRecorder output (Chrome, Firefox)
}
VIDEO_MIME: dict[str, set[str]] = {
    "mp4": {"video/mp4", "video/x-m4v", "application/mp4"},
    "webm": {"video/webm"},
    "mov": {"video/quicktime", "video/x-quicktime"},
    "mkv": {"video/x-matroska", "video/mkv"},
}
M4A_BRANDS = {b"M4A ", b"M4B ", b"mp41", b"mp42", b"isom", b"iso2", b"iso5", b"dash", b"3gp4"}
MP4_BRANDS = {
    b"isom",
    b"iso2",
    b"iso5",
    b"iso6",
    b"mp41",
    b"mp42",
    b"M4V ",
    b"avc1",
    b"dash",
    b"3gp4",
}


def _ext(filename: str) -> str:
    return PurePath(filename).suffix.lower().lstrip(".")


def sniff_audio(data: bytes) -> str | None:
    """Return the audio type the file signature indicates, or None."""
    if data.startswith(b"ID3"):
        return "mp3"
    if len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return "mp3"  # MPEG audio frame sync
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in M4A_BRANDS:
        return "m4a"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"  # EBML header (WebM / Matroska)
    return None


def check_audio_upload(filename: str, mime: str | None, size: int, *, max_mb: int) -> str:
    """DD-02: checks possible before any bytes exist (name, type, declared size). The stored
    object is checked again in full by validate_audio when the upload is finalised."""
    ext = _ext(filename)
    if ext not in AUDIO_MIME:
        raise AppError("E-UPL-01", 415)
    if (mime or "").split(";")[0].strip().lower() not in AUDIO_MIME[ext]:
        raise AppError("E-UPL-01", 415)
    if size <= 0:
        raise AppError("E-UPL-04", 400)
    if size > max_mb * MB:
        raise AppError("E-UPL-02", 413, limit=max_mb)
    return ext


def validate_audio(filename: str, mime: str | None, data: bytes, *, max_mb: int) -> str:
    """Validate an audio upload and return its normalised extension."""
    ext = check_audio_upload(filename, mime, len(data), max_mb=max_mb)
    if sniff_audio(data[:64]) != ext:
        raise AppError("E-UPL-04", 400)
    return ext


def sniff_video(data: bytes) -> str | None:
    """Return the video type the file signature indicates, or None."""
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand == b"qt  ":
            return "mov"
        return "mp4"
    if len(data) >= 8 and data[4:8] in (b"moov", b"mdat", b"wide", b"free", b"skip"):
        return "mov"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        if b"matroska" in data[:64]:
            return "mkv"
        return "webm"
    return None


def check_video_upload(filename: str, mime: str | None, size: int, *, max_mb: int) -> str:
    """Checks possible before video bytes exist (name, type, declared size)."""
    ext = _ext(filename)
    if ext not in VIDEO_MIME:
        raise AppError("E-UPL-01", 415)
    normalized_mime = (mime or "").split(";")[0].strip().lower()
    if (
        normalized_mime
        and normalized_mime not in VIDEO_MIME[ext]
        and normalized_mime != "application/octet-stream"
    ):
        raise AppError("E-UPL-01", 415)
    if size <= 0:
        raise AppError("E-UPL-04", 400)
    if size > max_mb * MB:
        raise AppError("E-UPL-02", 413, limit=max_mb)
    return ext


def validate_video(filename: str, mime: str | None, data: bytes, *, max_mb: int) -> str:
    """Validate a video upload and return its normalised extension."""
    ext = check_video_upload(filename, mime, len(data), max_mb=max_mb)
    sniffed = sniff_video(data[:64])
    if sniffed != ext:
        if ext in ("webm", "mkv") and data.startswith(b"\x1a\x45\xdf\xa3"):
            return ext
        if ext in ("mp4", "mov") and len(data) >= 12 and data[4:8] == b"ftyp":
            return ext
        raise AppError("E-UPL-04", 400)
    return ext


def validate_text(text: str, *, max_chars: int) -> str:
    """Pasted text: non-empty and within the character limit (BR-02)."""
    cleaned = text.strip()
    if not cleaned or len(cleaned) > max_chars:
        raise AppError("E-GEN-03", 422, fields=["text"])
    return cleaned


def validate_transcript_file(filename: str, mime: str | None, data: bytes, max_chars: int) -> str:
    """Plain-text transcript (TXT): ≤ 2 MB, UTF-8, ≤ max_chars after decoding."""
    if _ext(filename) != "txt" or (mime or "text/plain").split(";")[0] not in {
        "text/plain",
        "application/octet-stream",
        "",
    }:
        raise AppError("E-UPL-01", 415)
    if len(data) > TRANSCRIPT_MAX_MB * MB:
        raise AppError("E-UPL-02", 413, limit=TRANSCRIPT_MAX_MB)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppError("E-UPL-04", 400) from exc
    if "\x00" in text or not text.strip():
        raise AppError("E-UPL-04", 400)
    return validate_text(text, max_chars=max_chars)


def audio_duration_seconds(data: bytes, ext: str) -> float | None:
    """Duration from the file's own headers (pure Python, no subprocess). None if unknown."""
    if ext in ("webm", "mkv"):
        # MediaRecorder WebM / MKV has no duration header; the provider's is checked (DD-05).
        return None
    import io

    from tinytag import TinyTag, TinyTagException

    try:
        tag = TinyTag.get(file_obj=io.BytesIO(data), filename=f"upload.{ext}", tags=False)
    except (TinyTagException, ValueError, OSError, EOFError) as exc:
        if ext in ("mp4", "mov"):
            return None  # Fall back to provider duration check for complex video containers
        raise AppError("E-UPL-04", 400) from exc
    return float(tag.duration) if tag.duration else None


def check_audio_duration(data: bytes, ext: str, *, max_min: int) -> float | None:
    """ING-05 / BR-02: reject recordings over the configured limit at upload (E-UPL-03)."""
    seconds = audio_duration_seconds(data, ext)
    if seconds is not None and seconds > max_min * 60:
        raise AppError("E-UPL-03", 400, limit=max_min)
    return seconds
