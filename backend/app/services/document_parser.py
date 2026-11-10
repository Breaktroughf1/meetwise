"""Transcript files -> segments (ING-03): TXT, DOCX, VTT, SRT. Pure functions, no I/O.

Untrusted input: size checked before parsing, DOCX archives inspected before inflating
(zip-bomb limits), XML parsed by python-docx with entity resolution off (no XXE), every parse
error reported as E-UPL-04. VTT/SRT keep cue timestamps (TC-11).
"""

import io
import re
import zipfile
from pathlib import PurePath

from app.core.errors import AppError
from app.services.file_validation import MB, TRANSCRIPT_MAX_MB
from app.services.transcript_text import Segment, parse_transcript_text

MIME: dict[str, set[str]] = {
    "txt": {"text/plain"},
    "vtt": {"text/vtt", "text/plain"},
    "srt": {"application/x-subrip", "text/srt", "text/plain"},
    "docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
}
ANY_MIME = {"", "application/octet-stream"}

# DOCX (zip) limits, checked from the archive directory before anything is inflated.
ZIP_MAX_MEMBERS = 1000
ZIP_MAX_TOTAL = 20 * MB
ZIP_MAX_RATIO = 100

_TIME = r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})"
_CUE = re.compile(rf"^\s*{_TIME}\s*-->\s*{_TIME}")
_VOICE = re.compile(r"<v(?:\.[\w.-]+)?\s+([^>]+)>", re.I)
_TAG = re.compile(r"<[^>]*>|\{\\[^}]*\}")
_SPEAKER = re.compile(r"^([A-Za-z][A-Za-z'-]*(?: [A-Za-z][A-Za-z'-]*){0,2}):\s+(.+)$")


def _ms(h: str | None, m: str, s: str, frac: str) -> int:
    return ((int(h or 0) * 60 + int(m)) * 60 + int(s)) * 1000 + int(frac)


def _unreadable() -> AppError:
    return AppError("E-UPL-04", 400)


def _decode(data: bytes) -> str:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _unreadable() from exc
    if "\x00" in text:
        raise _unreadable()
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _cues(text: str) -> list[Segment]:
    """Shared VTT/SRT cue reader: timing line, then text lines until a blank line."""
    segments: list[Segment] = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = _CUE.match(lines[i])
        if not m:
            i += 1
            continue
        start, end = _ms(*m.groups()[:4]), _ms(*m.groups()[4:])
        i += 1
        body: list[str] = []
        while i < len(lines) and lines[i].strip():
            body.append(lines[i].strip())
            i += 1
        raw = " ".join(body)
        voice = _VOICE.search(raw)
        speaker = voice.group(1).strip()[:60] if voice else None
        clean = " ".join(_TAG.sub("", raw).split())
        if not speaker and (sp := _SPEAKER.match(clean)):
            speaker, clean = sp.group(1), sp.group(2)
        if clean:
            segments.append(Segment(len(segments), start, end, speaker, clean))
    return segments


def _docx_lines(data: bytes) -> list[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            if len(infos) > ZIP_MAX_MEMBERS or "word/document.xml" not in z.namelist():
                raise _unreadable()
            total = sum(i.file_size for i in infos)
            if total > ZIP_MAX_TOTAL or any(
                i.compress_size
                and i.file_size / i.compress_size > ZIP_MAX_RATIO
                and i.file_size > MB
                for i in infos
            ):
                raise _unreadable()
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        doc = Document(io.BytesIO(data))
        lines: list[str] = []
        for block in doc.element.body.iterchildren():
            tag = block.tag.rsplit("}", 1)[-1]
            if tag == "p":
                lines.append(Paragraph(block, doc).text)
            elif tag == "tbl":
                for row in Table(block, doc).rows:
                    cells = [c.text.strip() for c in row.cells]
                    lines.append(" | ".join(c for c in cells if c))
        return lines
    except AppError:
        raise
    except Exception as exc:  # BadZipFile, KeyError, lxml errors, ...: not a usable document
        raise _unreadable() from exc


def parse_transcript_file(
    filename: str, mime: str | None, data: bytes, *, max_chars: int
) -> list[Segment]:
    ext = PurePath(filename).suffix.lower().lstrip(".")
    kind = (mime or "").split(";")[0].strip().lower()
    if ext not in MIME or (kind not in MIME[ext] and kind not in ANY_MIME):
        raise AppError("E-UPL-01", 415)
    if len(data) > TRANSCRIPT_MAX_MB * MB:
        raise AppError("E-UPL-02", 413, limit=TRANSCRIPT_MAX_MB)
    if not data.strip():
        raise _unreadable()

    if ext == "docx":
        if not data.startswith(b"PK\x03\x04"):
            raise _unreadable()
        segments = parse_transcript_text("\n".join(_docx_lines(data)))
    else:
        text = _decode(data)
        if ext == "vtt":
            if not text.lstrip().startswith("WEBVTT"):
                raise _unreadable()
            segments = _cues(text)
        elif ext == "srt":
            segments = _cues(text)
        else:
            segments = parse_transcript_text(text)

    if not segments:
        raise _unreadable()
    if sum(len(s.text) for s in segments) > max_chars:
        raise AppError("E-GEN-03", 422, fields=["file"])
    return segments
