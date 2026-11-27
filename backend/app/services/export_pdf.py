"""PDF export (EXP-01) with ReportLab (BSD licence): the same content and order as the Markdown
export (FSD §6). Long tables flow across pages with a repeated header row; the AI disclaimer is
always at the end (BR-20).

All AI and user text is XML-escaped before it reaches a Paragraph, because ReportLab parses a
small markup language there (tags, links, images): AI output must render as plain text.
"""

import io
import re
import unicodedata
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.services.export_md import DISCLAIMER, STATUS_LABEL, UNCONFIRMED, ExportMeeting, mmss

_styles = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=_styles["Heading1"], fontSize=18, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=_styles["Heading2"], fontSize=13, spaceBefore=10, spaceAfter=4)
H3 = ParagraphStyle("h3", parent=_styles["Heading3"], fontSize=11, spaceBefore=4, spaceAfter=2)
BODY = ParagraphStyle("body", parent=_styles["BodyText"], fontSize=10, leading=13)
MUTED = ParagraphStyle("muted", parent=BODY, textColor=colors.HexColor("#475569"))
CELL = ParagraphStyle("cell", parent=BODY, fontSize=9, leading=11)
CELL_HEAD = ParagraphStyle("cellhead", parent=CELL, fontName="Helvetica-Bold")


def _p(text: object, style: ParagraphStyle = BODY) -> Paragraph:
    """Plain text only: whitespace flattened, markup characters escaped."""
    return Paragraph(escape(" ".join(str(text).split())), style)


def _bullets(items: list[Paragraph]) -> ListFlowable:
    return ListFlowable(
        [ListItem(i, leftIndent=12) for i in items], bulletType="bullet", start="•", leftIndent=12
    )


def pdf_filename(title: str, meeting_date) -> str:
    """PRD EXP-01: meeting-notes-YYYY-MM-DD-<slug>.pdf (ASCII slug, at most 40 characters)."""
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:40].strip("-") or "meeting"
    return f"meeting-notes-{meeting_date.isoformat()}-{slug}.pdf"


def render_pdf(m: ExportMeeting, *, include_unconfirmed: bool = True) -> bytes:
    decisions = [d for d in m.decisions if include_unconfirmed or d.confirmed]
    tasks = [t for t in m.tasks if include_unconfirmed or t.confirmed]
    duration = mmss(m.duration_seconds * 1000) if m.duration_seconds is not None else "—"
    people = ", ".join(" ".join(p.split()) for p in m.participants) or "Not listed"

    story: list = [
        _p(m.title, H1),
        _p(
            f"Date: {m.meeting_date.isoformat()} · Duration: {duration} · Participants: {people}",
            MUTED,
        ),
        _p("Overview", H2),
        _p(m.overview),
        _p("Key points", H2),
    ]
    if m.key_points:
        for topic in m.key_points:
            points = [_p(pt) for pt in topic.get("points", [])]  # type: ignore[union-attr]
            story.append(KeepTogether([_p(topic.get("topic", ""), H3), _bullets(points)]))
    else:
        story.append(_p("None"))

    story.append(_p("Decisions", H2))
    if decisions:
        items = []
        for d in decisions:
            text = d.text + ("" if d.confirmed else UNCONFIRMED)
            parts = [_p(text)]
            if d.evidence:
                when = f" ({mmss(d.start_ms)})" if d.start_ms is not None else ""
                parts.append(_p(f'"{d.evidence}"{when}', MUTED))
            items.append(ListItem(parts, leftIndent=14))
        story.append(ListFlowable(items, bulletType="1", leftIndent=14))
    else:
        story.append(_p("None recorded."))

    story.append(_p("Action items", H2))
    rows = [[_p(h, CELL_HEAD) for h in ("Task", "Owner", "Due", "Status")]]
    for t in tasks:
        due = t.due_date.isoformat() if t.due_date else (t.due_date_text or "Not specified")
        rows.append(
            [
                _p(t.text + ("" if t.confirmed else UNCONFIRMED), CELL),
                _p(t.owner or "Not specified", CELL),
                _p(due, CELL),
                _p(STATUS_LABEL.get(t.status, t.status), CELL),
            ]
        )
    if tasks:
        table = Table(rows, colWidths=[88 * mm, 32 * mm, 30 * mm, 24 * mm], repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(table)
    else:
        story.append(_p("None recorded."))

    story.append(_p("Open questions", H2))
    story.append(_bullets([_p(q) for q in m.open_questions]) if m.open_questions else _p("None"))

    story += [Spacer(1, 8 * mm), _p(DISCLAIMER.strip("_"), MUTED)]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=" ".join(m.title.split())[:200],
        author="MeetWise",
        creator="MeetWise",
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawString(
        18 * mm, 10 * mm, "MeetWise · AI-generated notes, review before relying on them"
    )
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()
