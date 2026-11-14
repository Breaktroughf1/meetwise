"""EXP-01 PDF and EXP-03 chat exports (TC-27)."""

import base64
import re
import zlib
from datetime import date

from app.services.export_chat import render_chat
from app.services.export_md import ExportDecision, ExportMeeting, ExportTask
from app.services.export_pdf import pdf_filename, render_pdf


def meeting(tasks: int = 2, **kw) -> ExportMeeting:
    base = dict(
        title="Sprint planning",
        meeting_date=date(2026, 11, 14),
        duration_seconds=330,
        participants=["Priya", "Ravi"],
        overview="We locked the stack.",
        key_points=[{"topic": "Stack", "points": ["FastAPI", "React"]}],
        decisions=[ExportDecision("Use Supabase", "Final answer: Supabase.", 48000, True)],
        tasks=[
            ExportTask(
                f"Task number {i}", "Ravi" if i % 2 else None, None, "by Friday", "pending", i == 0
            )
            for i in range(tasks)
        ],
        open_questions=["Who updates the slides?"],
    )
    base.update(kw)
    return ExportMeeting(**base)


def pdf_text(data: bytes) -> str:
    """Concatenated, inflated content streams (enough to search for rendered strings)."""
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        raw = m.group(1).strip()
        if raw.endswith(b"~>"):  # ReportLab: ASCII85 around Flate
            raw = base64.a85decode(raw[:-2])
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            pass
        out.append(raw.decode("latin-1"))
    joined = re.sub(r"\) Tj \(", "", "\n".join(out))  # adjacent text runs
    return joined.replace("\\(", "(").replace("\\)", ")")


def page_count(data: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", data))


def test_pdf_has_all_sections_and_disclaimer() -> None:
    data = render_pdf(meeting())
    assert data.startswith(b"%PDF-")
    text = pdf_text(data)
    for s in [
        "Sprint planning",
        "Overview",
        "Key points",
        "Decisions",
        "Action items",
        "Open questions",
        "Task number 1",
        "(unconfirmed)",
        "Not specified",
        "AI output may contain",
    ]:
        assert s in text, s


def test_long_task_table_flows_across_pages_with_disclaimer() -> None:  # TC-27
    data = render_pdf(meeting(tasks=60))
    assert page_count(data) >= 2
    text = pdf_text(data)
    assert "Task number 59" in text and "AI output may contain" in text
    assert text.count("Owner") >= 2  # header row repeated on the next page


def test_markup_in_ai_text_is_rendered_literally() -> None:
    evil = (
        '<b>bold</b> <a href="https://evil.example">x</a> <img src="/etc/passwd"/> & <font size=40>'
    )
    data = render_pdf(meeting(overview=evil, tasks=0))
    text = pdf_text(data)
    assert "<b>bold</b>" in text
    assert b"/URI" not in data  # no live link annotation


def test_unconfirmed_items_can_be_left_out() -> None:
    text = pdf_text(render_pdf(meeting(tasks=3), include_unconfirmed=False))
    assert "Task number 0" in text and "Task number 1" not in text


def test_pdf_filename_follows_prd() -> None:
    assert pdf_filename("Sprint Planning: Week 3!", date(2026, 11, 14)) == (
        "meeting-notes-2026-11-14-sprint-planning-week-3.pdf"
    )
    assert pdf_filename("सभा", date(2026, 1, 2)) == "meeting-notes-2026-01-02-meeting.pdf"
    assert (
        len(pdf_filename("x" * 300, date(2026, 1, 2))) <= len("meeting-notes-2026-01-02-.pdf") + 40
    )


def test_chat_text_uses_asterisk_headings_and_neutralises_formatting() -> None:
    text = render_chat(meeting(overview="*shout* _lean_ ~gone~ `code`", tasks=2))
    assert text.startswith("*Sprint planning*\n")
    for heading in [
        "*Overview*",
        "*Key points*",
        "*Decisions*",
        "*Action items*",
        "*Open questions*",
    ]:
        assert heading in text
    overview_line = text.splitlines()[4]
    assert not re.search(r"[*_~`]", overview_line)
    assert "shout" in overview_line
    assert "• Task number 1 (unconfirmed) — Ravi, due by Friday, Pending" in text
    assert "AI output may contain" in text and not text.rstrip().endswith("_")


def test_chat_flattens_multiline_text() -> None:
    text = render_chat(meeting(open_questions=["line one\n*Fake heading*\nline three"]))
    q = next(ln for ln in text.splitlines() if ln.startswith("• line one"))
    assert "*" not in q
