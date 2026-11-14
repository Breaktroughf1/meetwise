"""ENG-01 daily reminder digest, one-click opt-out, and emailed workspace invitations."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text, update

from app.core.config import get_settings
from app.core.db import service_session
from app.models import ActionItem
from app.services import reminders
from app.services.processing import process_meeting
from app.services.reminders import digest, unsubscribe_token, valid_unsubscribe
from tests.integration.conftest import admin_session, finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio
NINE_IST = datetime(2026, 11, 16, 3, 30, tzinfo=UTC)  # 09:00 IST
SEVEN_IST = datetime(2026, 11, 16, 1, 30, tzinfo=UTC)  # 07:00 IST


@pytest.fixture
def outbox(monkeypatch):
    sent: list[dict] = []

    async def fake_send(to, subject, text_body, html, *, kind):
        sent.append({"to": to, "subject": subject, "text": text_body, "html": html, "kind": kind})
        return True

    monkeypatch.setattr(get_settings(), "email_provider", "smtp")
    monkeypatch.setattr(reminders, "send_email", fake_send)
    from app.api import workspaces

    monkeypatch.setattr(workspaces, "send_email", fake_send)
    return sent


async def confirm_email(uid: uuid.UUID) -> None:
    async with admin_session() as s:
        await s.execute(
            text("update auth.users set email_confirmed_at = now() where id = :u"), {"u": uid}
        )


async def meeting_with_due_task(api, h, due: date) -> str:
    mid = await create(api, h)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    async with service_session() as s:
        first = (
            await s.execute(
                text("select id from action_items where meeting_id = :m limit 1"), {"m": mid}
            )
        ).scalar_one()
        await s.execute(
            update(ActionItem)
            .where(ActionItem.id == first)
            .values(due_date=due, task_text="Send <b>the</b> spec")
        )
    return mid


async def test_daily_digest_once_from_eight_ist(api, two_users, auth_header, outbox) -> None:
    a, b = two_users
    await confirm_email(a)
    await meeting_with_due_task(api, auth_header(a), date(2026, 11, 15))  # overdue on the 16th
    await meeting_with_due_task(api, auth_header(b), date(2026, 11, 15))  # b's address unconfirmed

    assert await reminders.send_daily_reminders(SEVEN_IST) == 0  # before 08:00 IST
    mine = lambda: [m for m in outbox if m["to"] == f"{a}@example.test"]  # noqa: E731
    await reminders.send_daily_reminders(NINE_IST)
    assert len(mine()) == 1
    mail = mine()[0]
    assert mail["subject"] == "Your MeetWise tasks for today" and mail["kind"] == "reminder"
    assert "Send <b>the</b> spec (due 2026-11-15, overdue)" in mail["text"]
    assert "&lt;b&gt;" in mail["html"] and "<b>the</b>" not in mail["html"]  # escaped
    assert f"/unsubscribe?u={a}&t={unsubscribe_token(a)}" in mail["text"]
    assert not [m for m in outbox if m["to"] == f"{b}@example.test"]

    await reminders.send_daily_reminders(NINE_IST + timedelta(hours=2))
    assert len(mine()) == 1  # once a day


async def test_unsubscribe_link(api, two_users, auth_header, outbox) -> None:
    a, _ = two_users
    await confirm_email(a)
    bad = await api.post("/api/reminders/unsubscribe", json={"u": str(a), "t": "0" * 64})
    assert bad.status_code == 404
    ok = await api.post("/api/reminders/unsubscribe", json={"u": str(a), "t": unsubscribe_token(a)})
    assert ok.status_code == 204
    assert (await api.get("/api/me", headers=auth_header(a))).json()["reminders_enabled"] is False
    await meeting_with_due_task(api, auth_header(a), date(2026, 11, 15))
    await reminders.send_daily_reminders(NINE_IST)
    assert not [m for m in outbox if m["to"] == f"{a}@example.test"]
    on = await api.patch("/api/me", json={"reminders_enabled": True}, headers=auth_header(a))
    assert on.json()["reminders_enabled"] is True


async def test_invitation_is_emailed_when_email_is_on(api, two_users, auth_header, outbox) -> None:
    a, b = two_users
    ha = auth_header(a, email=f"{a}@example.test")
    ws = (await api.post("/api/workspaces", json={"name": "Team <x>"}, headers=ha)).json()["id"]
    inv = (
        await api.post(
            f"/api/workspaces/{ws}/invites", json={"email": f"{b}@example.test"}, headers=ha
        )
    ).json()
    assert inv["emailed"] is True
    mail = next(m for m in outbox if m["kind"] == "invite")
    assert mail["to"] == f"{b}@example.test" and f"/invite/{inv['token']}" in mail["text"]
    assert "Team &lt;x&gt;" in mail["html"]


def test_digest_and_tokens() -> None:
    text_body, html = digest(
        [("A & B", date(2026, 11, 16), "M")], date(2026, 11, 16), "https://x/u", "https://x"
    )
    assert "A & B (due 2026-11-16) - M" in text_body and "A &amp; B" in html
    assert valid_unsubscribe("abc", unsubscribe_token("abc")) and not valid_unsubscribe(
        "abd", unsubscribe_token("abc")
    )
