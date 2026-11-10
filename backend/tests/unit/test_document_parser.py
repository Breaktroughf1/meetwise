"""Transcript files: TXT, DOCX, VTT, SRT (ING-03, TC-10, TC-11). Written before the parser."""

import io
import zipfile

import pytest
from docx import Document

from app.core.errors import AppError
from app.services.document_parser import parse_transcript_file

MAX = 120_000

VTT = """WEBVTT

NOTE produced by a meeting tool

1
00:00:01.000 --> 00:00:04.500
<v Priya>Okay, let's start.</v>

00:05.000 --> 00:07.250
<v Ravi>I'll send the <b>API spec</b>
by Friday.</v>

01:02:03.000 --> 01:02:05.000
Anita: Sure.
"""

SRT = """1
00:00:01,000 --> 00:00:04,500
Priya: Okay, let's start.

2
00:00:05,000 --> 00:00:07,250
<i>Ravi: I'll send the API spec</i>
by Friday.
"""


def docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("Sprint planning", level=1)
    doc.add_paragraph("Priya: Okay, let's start.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Owner"
    table.cell(0, 1).text = "Task"
    table.cell(1, 0).text = "Ravi"
    table.cell(1, 1).text = "API spec"
    doc.add_paragraph("Ravi: I'll send it by Friday.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_vtt_keeps_timestamps_and_voice_speakers() -> None:  # TC-11
    segs = parse_transcript_file("m.vtt", "text/vtt", VTT.encode(), max_chars=MAX)
    assert [(s.start_ms, s.end_ms, s.speaker, s.text) for s in segs] == [
        (1000, 4500, "Priya", "Okay, let's start."),
        (5000, 7250, "Ravi", "I'll send the API spec by Friday."),
        (3_723_000, 3_725_000, "Anita", "Sure."),
    ]
    assert [s.idx for s in segs] == [0, 1, 2]


def test_srt_keeps_timestamps_and_strips_tags() -> None:
    segs = parse_transcript_file("m.srt", "application/x-subrip", SRT.encode(), max_chars=MAX)
    assert [(s.start_ms, s.speaker, s.text) for s in segs] == [
        (1000, "Priya", "Okay, let's start."),
        (5000, "Ravi", "I'll send the API spec by Friday."),
    ]


def test_docx_text_in_order_with_tables() -> None:  # TC-10
    segs = parse_transcript_file(
        "m.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        docx_bytes(),
        max_chars=MAX,
    )
    texts = [s.text for s in segs]
    assert texts[0] == "Sprint planning"
    assert texts[1] == "Okay, let's start." and segs[1].speaker == "Priya"
    assert texts.index("Owner | Task") < texts.index("Ravi | API spec") < len(texts) - 1
    assert segs[-1].speaker == "Ravi" and segs[-1].text == "I'll send it by Friday."


def test_txt_still_works() -> None:
    segs = parse_transcript_file("m.txt", "text/plain", b"Priya: hi there", max_chars=MAX)
    assert (segs[0].speaker, segs[0].text) == ("Priya", "hi there")


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("m.vtt", b"not a vtt file\n00:01.000 --> 00:02.000\nhi"),  # missing WEBVTT header
        ("m.srt", b"just some prose without any cues"),
        ("m.docx", b"PK\x03\x04 definitely not a real zip"),
        ("m.docx", b"%PDF-1.7 renamed"),
        ("m.vtt", b"WEBVTT\n\n"),  # no cues
    ],
)
def test_disguised_or_empty_files_are_unreadable(name: str, data: bytes) -> None:
    with pytest.raises(AppError) as exc:
        parse_transcript_file(name, "application/octet-stream", data, max_chars=MAX)
    assert exc.value.code == "E-UPL-04"


def test_docx_zip_bomb_is_rejected_without_inflating() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", b"\0" * (60 * 1024 * 1024))  # 60 MB -> ~60 KB
    assert len(buf.getvalue()) < 2 * 1024 * 1024
    with pytest.raises(AppError) as exc:
        parse_transcript_file(
            "bomb.docx", "application/octet-stream", buf.getvalue(), max_chars=MAX
        )
    assert exc.value.code == "E-UPL-04"


def test_docx_external_entities_are_not_resolved() -> None:  # XXE
    raw = io.BytesIO(docx_bytes())
    out = io.BytesIO()
    with zipfile.ZipFile(raw) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = data.replace(
                    b"<?xml version='1.0' encoding='UTF-8' standalone='yes'?>",
                    b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]>',
                ).replace(b"Okay, let's start.", b"&x;")
            zout.writestr(item, data)
    try:
        segs = parse_transcript_file(
            "x.docx", "application/octet-stream", out.getvalue(), max_chars=MAX
        )
    except AppError as exc:
        assert exc.code == "E-UPL-04"
        return
    assert "root:" not in " ".join(s.text for s in segs)


def test_unsupported_extension_and_mime() -> None:
    with pytest.raises(AppError) as exc:
        parse_transcript_file("m.pdf", "application/pdf", b"%PDF", max_chars=MAX)
    assert exc.value.code == "E-UPL-01"
    with pytest.raises(AppError) as exc:
        parse_transcript_file("m.vtt", "image/png", VTT.encode(), max_chars=MAX)
    assert exc.value.code == "E-UPL-01"


def test_over_two_megabytes_and_over_char_limit() -> None:
    with pytest.raises(AppError) as exc:
        parse_transcript_file("m.srt", "text/plain", b"x" * (2 * 1024 * 1024 + 1), max_chars=MAX)
    assert exc.value.code == "E-UPL-02"
    with pytest.raises(AppError) as exc:
        parse_transcript_file("m.txt", "text/plain", b"Priya: " + b"a" * 200, max_chars=100)
    assert exc.value.code == "E-GEN-03"
