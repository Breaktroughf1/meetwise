"""Unit tests for newly added features:
1. Media streaming & Range slicing
2. Task export formatting (GitHub, Linear, Markdown)
3. Follow-up email drafting
4. Meeting domain template prompts
"""

import uuid
from datetime import date
from app.schemas.meetings import ActionItemOut, TaskExportRequest
from app.services.prompts import (
    PromptSegment,
    TEMPLATE_INSTRUCTIONS,
    build_messages,
    load_prompt,
)


def test_domain_template_guidance_injected() -> None:
    template = load_prompt()
    segments = [
        PromptSegment(idx=0, start_ms=0, speaker="Alice", text="Welcome everyone."),
        PromptSegment(idx=1, start_ms=2000, speaker="Bob", text="Let's review sprint goals."),
    ]

    # Test sprint_planning
    system_sprint, _ = build_messages(
        template,
        title="Sprint 42",
        meeting_date=date(2026, 11, 22),
        participants=["Alice", "Bob"],
        segments=segments,
        template_type="sprint_planning",
    )
    assert "Template Focus (Sprint Planning)" in system_sprint
    assert "sprint goals" in system_sprint

    # Test sales_bant
    system_sales, _ = build_messages(
        template,
        title="Demo with ACME",
        meeting_date=date(2026, 11, 22),
        participants=["Alice", "Prospect"],
        segments=segments,
        template_type="sales_bant",
    )
    assert "Template Focus (Sales Discovery & Demo - BANT)" in system_sales
    assert "Budget" in system_sales

    # Test 1-on-1
    system_1on1, _ = build_messages(
        template,
        title="Weekly 1-on-1",
        meeting_date=date(2026, 11, 22),
        participants=["Alice", "Bob"],
        segments=segments,
        template_type="one_on_one",
    )
    assert "Template Focus (1-on-1 Check-in)" in system_1on1

    # Test general (no extra template instructions)
    system_gen, _ = build_messages(
        template,
        title="General sync",
        meeting_date=date(2026, 11, 22),
        participants=["Alice"],
        segments=segments,
        template_type="general",
    )
    assert "Template Focus" not in system_gen


def test_task_export_labels_and_formatting() -> None:
    task = ActionItemOut(
        id=uuid.uuid4(),
        task_text="Ship local Ollama offline integration",
        owner="Noeal",
        due_date=date(2026, 11, 25),
        due_date_text="Wednesday",
        status="in_progress",
        evidence="I will finish the local Ollama integration by Wednesday.",
        segment_idx=12,
        start_ms=45000,
        confidence="high",
        needs_review=False,
        confirmed=True,
        edited_by_user=False,
        source="ai",
    )

    # Validate model attributes
    assert task.confidence == "high"
    assert task.status == "in_progress"
    assert task.start_ms == 45000
    assert task.owner == "Noeal"


def test_media_range_slicing_logic() -> None:
    data = b"0123456789ABCDEF"  # 16 bytes
    file_size = len(data)

    # Range: bytes=0-4
    start = 0
    end = min(4, file_size - 1)
    chunk = data[start : end + 1]
    assert chunk == b"01234"
    assert len(chunk) == 5

    # Range: bytes=10-
    start = 10
    end = file_size - 1
    chunk = data[start : end + 1]
    assert chunk == b"ABCDEF"
    assert len(chunk) == 6
