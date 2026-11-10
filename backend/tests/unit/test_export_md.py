from datetime import date

from app.services.export_md import (
    DISCLAIMER,
    ExportDecision,
    ExportMeeting,
    ExportTask,
    render_markdown,
)


def meeting(**kw) -> ExportMeeting:
    base = dict(
        title="Capstone sprint planning",
        meeting_date=date(2026, 11, 14),
        duration_seconds=305,
        participants=["Priya", "Ravi"],
        overview="The team locked the stack.",
        key_points=[{"topic": "Stack", "points": ["FastAPI backend", "React frontend"]}],
        decisions=[ExportDecision("Use Supabase.", "Final answer: Supabase.", 48000, True)],
        tasks=[
            ExportTask(
                "Write the API spec", "Ravi", date(2026, 11, 20), "by Friday", "pending", True
            ),
            ExportTask("Update slides", None, None, None, "in_progress", False),
            ExportTask("Wireframes", "Anita", None, "next week sometime", "pending", False),
        ],
        open_questions=["Report template?"],
    )
    base.update(kw)
    return ExportMeeting(**base)


def test_follows_the_fsd_format() -> None:
    md = render_markdown(meeting())
    assert md.startswith("# Capstone sprint planning\n")
    assert "**Date:** 2026-11-14 · **Duration:** 05:05 · **Participants:** Priya, Ravi" in md
    assert "## Overview\nThe team locked the stack." in md
    assert "### Stack\n- FastAPI backend\n- React frontend" in md
    assert '1. Use Supabase. — _"Final answer: Supabase."_ (00:48)' in md
    assert "| Write the API spec | Ravi | 2026-11-20 | Pending |" in md
    assert "| Update slides (unconfirmed) | Not specified | Not specified | In progress |" in md
    assert "| Wireframes (unconfirmed) | Anita | next week sometime | Pending |" in md
    assert "## Open questions\n- Report template?" in md
    assert md.rstrip().endswith(DISCLAIMER)  # BR-20


def test_can_exclude_unconfirmed_items() -> None:
    md = render_markdown(meeting(), include_unconfirmed=False)
    assert "Update slides" not in md and "Write the API spec" in md
    assert DISCLAIMER in md


def test_ai_text_cannot_break_structure() -> None:
    md = render_markdown(
        meeting(
            overview="line one\n# Injected heading",
            tasks=[ExportTask("a | b\nc", "R|x", None, None, "pending", True)],
        )
    )
    assert "\n# Injected" not in md
    assert "| a \\| b c | R\\|x | Not specified | Pending |" in md


def test_empty_sections_and_unknowns() -> None:
    md = render_markdown(
        meeting(
            duration_seconds=None,
            participants=[],
            key_points=[],
            decisions=[],
            tasks=[],
            open_questions=[],
        )
    )
    assert "**Duration:** — · **Participants:** Not listed" in md
    assert "None recorded." in md


def test_ai_text_cannot_inject_links_images_or_html() -> None:  # audit v2
    md = render_markdown(
        meeting(
            overview="See ![x](https://evil.example/pixel.png) and [docs](javascript:alert(1))"
            " <img src=x>",
            open_questions=["**bold** _it_ `code` ~~s~~"],
        )
    )
    overview = md.split("## Overview\n", 1)[1].split("\n", 1)[0]
    import re

    for syntax in (r"!\[", r"\[docs\]\(", r"<img"):  # no *unescaped* link/image/HTML syntax
        assert not re.search(r"(?<!\\)" + syntax, overview), syntax
    assert "\\!\\[x\\]" in overview and "\\<img" in overview
    assert "- \\*\\*bold\\*\\* \\_it\\_ \\`code\\` \\~\\~s\\~\\~" in md
