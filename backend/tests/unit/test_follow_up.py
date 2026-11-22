"""Follow-up drafts: plain text for the app, escaped HTML for email."""

from dataclasses import dataclass
from datetime import date

from app.services.follow_up import build_follow_up


@dataclass
class D:
    decision_text: str


@dataclass
class T:
    task_text: str
    owner: str | None
    due_date: date | None
    due_date_text: str | None


EVIL = '<img src=x onerror="alert(1)">'


def build(**over):
    args = dict(
        title=f"Plan {EVIL}",
        meeting_date=date(2026, 11, 20),
        overview=f"Overview {EVIL}",
        decisions=[D(f"Use {EVIL}")],
        tasks=[T(f"Task {EVIL}", f"Ravi {EVIL}", None, "by Friday")],
        open_questions=[f"Q {EVIL}"],
        link='https://app.example/meetings/1"><script>',
    )
    args.update(over)
    return build_follow_up(**args)


def test_html_part_escapes_every_value() -> None:
    d = build()
    assert "<img" not in d.body_html and "<script>" not in d.body_html
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in d.body_html
    assert 'href="https://app.example/meetings/1&quot;&gt;&lt;script&gt;"' in d.body_html


def test_text_part_keeps_values_verbatim_and_flags_unknowns() -> None:
    d = build(tasks=[T("Slides", None, None, None)], decisions=[], open_questions=[])
    assert d.subject.startswith("[Follow-up] Plan <img")
    assert "• [ ] Slides (Owner: Unassigned, Due: No due date)" in d.body_text
    assert "• No formal decisions recorded." in d.body_text
    assert "OPEN QUESTIONS" not in d.body_text and "Open Questions" not in d.body_html


def test_due_date_prefers_resolved_date() -> None:
    d = build(tasks=[T("Spec", "Ravi", date(2026, 11, 13), "by Friday")])
    assert "Due: 2026-11-13" in d.body_text
