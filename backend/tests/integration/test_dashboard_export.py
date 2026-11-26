"""Dashboard counts (S-03, TC-26) and Markdown export (EXP-02)."""

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import update

from app.core.db import service_session
from app.models import ActionItem
from app.services.processing import process_meeting
from app.services.providers.fake import DEMO_TRANSCRIPT

pytestmark = pytest.mark.asyncio


async def completed(api, headers) -> str:
    res = await api.post(
        "/api/meetings",
        headers=headers,
        data={
            "title": "Capstone sprint planning",
            "meeting_date": date.today().isoformat(),
            "source_type": "pasted_text",
            "consent": "true",
            "participants": ["Priya", "Ravi", "Anita"],
            "text": DEMO_TRANSCRIPT.read_text(),
        },
    )
    mid = res.json()["id"]
    await process_meeting(uuid.UUID(mid))
    return mid


async def test_dashboard_counts_and_overdue(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    empty = (await api.get("/api/dashboard", headers=h)).json()
    assert empty == {"meetings": 0, "open_tasks": 0, "overdue": 0, "recent": [], "by_template": {}}

    mid = await completed(api, h)
    async with service_session() as s:  # TC-26: one task due yesterday, one completed+overdue
        items = list(
            (
                await s.execute(
                    ActionItem.__table__.select().where(ActionItem.meeting_id == uuid.UUID(mid))
                )
            ).all()
        )
        await s.execute(
            update(ActionItem)
            .where(ActionItem.id == items[0].id)
            .values(due_date=date.today() - timedelta(days=1), status="pending")
        )
        await s.execute(
            update(ActionItem)
            .where(ActionItem.id == items[1].id)
            .values(due_date=date.today() - timedelta(days=1), status="completed")
        )
    d = (await api.get("/api/dashboard", headers=h)).json()
    assert d["meetings"] == 1 and d["open_tasks"] == 3 and d["overdue"] == 1
    assert [m["id"] for m in d["recent"]] == [mid]
    assert d["by_template"] == {"general": 1}
    # Another user sees nothing of A's.
    other = (await api.get("/api/dashboard", headers=auth_header(b))).json()
    assert other["meetings"] == 0 and other["open_tasks"] == 0 and other["by_template"] == {}


async def test_markdown_export(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    mid = await completed(api, h)
    res = await api.get(f"/api/meetings/{mid}/export?format=md", headers=h)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/markdown")
    assert "attachment;" in res.headers["content-disposition"]
    md = res.text
    assert md.startswith("# Capstone sprint planning")
    assert "## Action items" in md and "(unconfirmed)" in md
    assert "Please review the transcript, decisions, owners and deadlines" in md
    only_confirmed = (
        await api.get(f"/api/meetings/{mid}/export?include_unconfirmed=false", headers=h)
    ).text
    assert "(unconfirmed)" not in only_confirmed
    assert (await api.get(f"/api/meetings/{mid}/export", headers=auth_header(b))).status_code == 404
    assert (await api.get(f"/api/meetings/{mid}/export?format=docx", headers=h)).status_code == 422


async def test_pdf_and_chat_exports(api, two_users, auth_header) -> None:  # EXP-01, EXP-03
    a, b = two_users
    h = auth_header(a)
    mid = await completed(api, h)
    res = await api.get(f"/api/meetings/{mid}/export?format=pdf", headers=h)
    assert res.status_code == 200 and res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF-")
    disposition = res.headers["content-disposition"]
    assert (
        'filename="meeting-notes-' in disposition and "-capstone-sprint-planning.pdf" in disposition
    )

    chat = await api.get(f"/api/meetings/{mid}/export?format=chat", headers=h)
    assert chat.status_code == 200 and chat.headers["content-type"].startswith("text/plain")
    assert chat.text.startswith("*Capstone sprint planning*") and "*Action items*" in chat.text
    assert "content-disposition" not in chat.headers  # copied, not downloaded

    for fmt in ("pdf", "chat"):
        r = await api.get(f"/api/meetings/{mid}/export?format={fmt}", headers=auth_header(b))
        assert r.status_code == 404
