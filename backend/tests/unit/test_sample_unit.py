"""ENG-04: the bundled sample goes through the normal analysis checks (no provider call)."""

import uuid

import pytest

from app.services import sample


def test_sample_transcript_is_bundled() -> None:
    text = sample.sample_transcript()
    assert text.startswith("Priya:") and "#" not in text and len(text.split()) > 200


@pytest.mark.asyncio
async def test_sample_notes_are_checked_like_any_meeting(monkeypatch) -> None:
    saved = {}

    async def fake_persist(meeting_id, outcome, *, provider):
        saved.update(meeting_id=meeting_id, outcome=outcome, provider=provider)

    monkeypatch.setattr(sample, "persist_analysis", fake_persist)
    mid = uuid.uuid4()
    await sample.analyze_sample(mid)
    outcome = saved["outcome"]
    assert saved["meeting_id"] == mid and saved["provider"] == "sample"
    assert outcome.decisions and outcome.action_items
    # No invented owners or dates: unknown values stay empty and are flagged for review.
    for item in outcome.action_items:
        if item.owner is None or (item.due_date_text and item.due_date is None):
            assert item.needs_review
