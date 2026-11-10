"""Markdown export (FSD §6, EXP-02). Pure function; all AI text is emitted as plain text."""

import re
from dataclasses import dataclass
from datetime import date

DISCLAIMER = (
    "_MeetWise generates automated meeting notes and task suggestions. AI output may contain "
    "omissions or errors. Please review the transcript, decisions, owners and deadlines before "
    "relying on or sharing the notes._"
)
STATUS_LABEL = {"pending": "Pending", "in_progress": "In progress", "completed": "Completed"}
UNCONFIRMED = " (unconfirmed)"


@dataclass(frozen=True)
class ExportDecision:
    text: str
    evidence: str | None
    start_ms: int | None
    confirmed: bool


@dataclass(frozen=True)
class ExportTask:
    text: str
    owner: str | None
    due_date: date | None
    due_date_text: str | None
    status: str
    confirmed: bool


@dataclass(frozen=True)
class ExportMeeting:
    title: str
    meeting_date: date
    duration_seconds: int | None
    participants: list[str]
    overview: str
    key_points: list[dict[str, object]]
    decisions: list[ExportDecision]
    tasks: list[ExportTask]
    open_questions: list[str]


def mmss(ms: int | None) -> str:
    if ms is None:
        return "—"
    s = ms // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


_MD_SPECIAL = re.compile(r"([\\`*_\[\]<>!|~])")


def _line(text: str) -> str:
    """AI and user text as inert Markdown: one line (no injected headings or structure) and
    Markdown/HTML syntax escaped, so links, images (tracking pixels) and raw HTML in AI output
    cannot render when the export is opened in a Markdown viewer."""
    return _MD_SPECIAL.sub(r"\\\1", " ".join(str(text).split()))


def _cell(text: str) -> str:
    return _line(text)  # '|' is already escaped


def render_markdown(m: ExportMeeting, *, include_unconfirmed: bool = True) -> str:
    decisions = [d for d in m.decisions if include_unconfirmed or d.confirmed]
    tasks = [t for t in m.tasks if include_unconfirmed or t.confirmed]
    duration = mmss(m.duration_seconds * 1000) if m.duration_seconds is not None else "—"
    people = ", ".join(_line(p) for p in m.participants) or "Not listed"

    out = [
        f"# {_line(m.title)}",
        f"**Date:** {m.meeting_date.isoformat()} · **Duration:** {duration} · "
        f"**Participants:** {people}",
        "",
        "## Overview",
        _line(m.overview),
        "",
        "## Key points",
    ]
    for topic in m.key_points:
        out.append(f"### {_line(str(topic.get('topic', '')))}")
        out.extend(f"- {_line(str(p))}" for p in topic.get("points", []))  # type: ignore[union-attr]
    if not m.key_points:
        out.append("- None")

    out += ["", "## Decisions"]
    for i, d in enumerate(decisions, 1):
        mark = "" if d.confirmed else UNCONFIRMED
        evidence = f' — _"{_line(d.evidence)}"_' if d.evidence else ""
        when = f" ({mmss(d.start_ms)})" if d.start_ms is not None else ""
        out.append(f"{i}. {_line(d.text)}{mark}{evidence}{when}")
    if not decisions:
        out.append("None recorded.")

    out += ["", "## Action items", "| Task | Owner | Due | Status |", "|---|---|---|---|"]
    for t in tasks:
        due = t.due_date.isoformat() if t.due_date else (t.due_date_text or "Not specified")
        task = _cell(t.text) + ("" if t.confirmed else UNCONFIRMED)
        out.append(
            f"| {task} | {_cell(t.owner or 'Not specified')} | {_cell(due)} | "
            f"{STATUS_LABEL.get(t.status, t.status)} |"
        )

    out += ["", "## Open questions"]
    out.extend(f"- {_line(q)}" for q in m.open_questions)
    if not m.open_questions:
        out.append("- None")

    out += ["", "---", DISCLAIMER, ""]
    return "\n".join(out)
