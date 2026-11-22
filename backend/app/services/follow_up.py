"""Follow-up email drafts: plain text for the app and the email's text part, and an HTML part in
which every meeting value is escaped (titles, decisions, tasks and owners are user- or AI-written,
so they are untrusted). Pure functions; the endpoint adds sending."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from html import escape
from typing import Protocol


class _Decision(Protocol):
    decision_text: str


class _Task(Protocol):
    task_text: str
    owner: str | None
    due_date: date | None
    due_date_text: str | None


@dataclass(frozen=True)
class FollowUpDraft:
    subject: str
    body_text: str
    body_html: str


def _due(task: _Task) -> str:
    if task.due_date:
        return task.due_date.isoformat()
    return task.due_date_text or "No due date"


def build_follow_up(
    *,
    title: str,
    meeting_date: date,
    overview: str,
    decisions: Sequence[_Decision],
    tasks: Sequence[_Task],
    open_questions: Sequence[str],
    link: str,
) -> FollowUpDraft:
    subject = f"[Follow-up] {title} - Key Decisions & Action Items"

    lines = [
        "Hi team,",
        "",
        f"Here is a summary of the key outcomes from our meeting '{title}' on {meeting_date}:",
        "",
        "--- OVERVIEW ---",
        overview,
        "",
        "--- KEY DECISIONS ---",
    ]
    lines += [f"• {d.decision_text}" for d in decisions] or ["• No formal decisions recorded."]
    lines += ["", "--- ACTION ITEMS ---"]
    lines += [
        f"• [ ] {t.task_text} (Owner: {t.owner or 'Unassigned'}, Due: {_due(t)})" for t in tasks
    ] or ["• No pending action items."]
    if open_questions:
        lines += ["", "--- OPEN QUESTIONS ---", *[f"• {q}" for q in open_questions]]
    lines += [
        "",
        f"Full notes and transcript evidence: {link}",
        "",
        "Best regards,",
        "MeetWise Assistant",
    ]

    e = escape
    decisions_html = "".join(f"<li>{e(d.decision_text)}</li>" for d in decisions) or (
        "<li><em>No formal decisions recorded.</em></li>"
    )
    tasks_html = (
        "".join(
            f"<li><strong>{e(t.task_text)}</strong> &mdash; <em>Owner:</em> "
            f"{e(t.owner or 'Unassigned')}, <em>Due:</em> {e(_due(t))}</li>"
            for t in tasks
        )
        or "<li><em>No pending action items.</em></li>"
    )
    questions_html = "".join(f"<li>{e(q)}</li>" for q in open_questions)
    h3 = '<h3 style="color: #1e1b4b; font-size: 16px; margin-top: 24px;">'
    questions_block = f"{h3}Open Questions</h3><ul>{questions_html}</ul>" if questions_html else ""
    body_html = (
        "<div style=\"font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, "
        'Helvetica, Arial, sans-serif; line-height: 1.6; color: #1e293b; max-width: 640px;">'
        f'<h2 style="color: #4338ca;">{e(title)}</h2>'
        f'<p style="color: #64748b; font-size: 14px;">Meeting date: {e(str(meeting_date))}</p>'
        f"{h3}Overview</h3><p>{e(overview)}</p>"
        f"{h3}Key Decisions</h3><ul>{decisions_html}</ul>"
        f"{h3}Action Items</h3><ul>{tasks_html}</ul>"
        f"{questions_block}"
        '<p style="font-size: 13px; color: #64748b;">Full notes and transcript evidence: '
        f'<a href="{e(link)}" style="color: #4f46e5;">Open in MeetWise</a></p>'
        "</div>"
    )
    return FollowUpDraft(subject=subject, body_text="\n".join(lines), body_html=body_html)
