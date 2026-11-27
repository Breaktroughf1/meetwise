"""ENG-01: daily digest at 08:00 IST of tasks due today or overdue, with a one-click opt-out.

The worker calls send_daily_reminders hourly; it only acts from 08:00 IST and sends each user at
most one digest per day (profiles.last_reminder_on). Task texts go only to the user's own
confirmed address; nothing is logged but counts.
"""

import hashlib
import hmac
import logging
import uuid
from datetime import UTC, date, datetime
from html import escape
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select, text

from app.core.config import get_settings
from app.core.db import service_session
from app.models import ActionItem, Meeting
from app.services.email import EmailError, enabled, send_email

log = logging.getLogger("meetwise.reminders")
IST = ZoneInfo("Asia/Kolkata")
SEND_HOUR_IST = 8
MAX_TASKS = 20
SUBJECT = "Your MeetWise tasks for today"


def unsubscribe_token(user_id: uuid.UUID | str) -> str:
    key = get_settings().link_secret.get_secret_value() or "meetwise-dev-link-secret"
    return hmac.new(key.encode(), f"unsubscribe:{user_id}".encode(), hashlib.sha256).hexdigest()


def valid_unsubscribe(user_id: str, token: str) -> bool:
    return hmac.compare_digest(unsubscribe_token(user_id), token)


def digest(tasks: list[tuple[str, date, str]], today: date, unsubscribe_url: str, app_url: str):
    """(text, html) bodies. tasks: (task text, due date, meeting title)."""
    lines = [
        f"- {t} (due {d.isoformat()}{', overdue' if d < today else ''}) - {m}" for t, d, m in tasks
    ]
    text_body = (
        "Tasks due today or overdue:\n\n"
        + "\n".join(lines)
        + f"\n\nOpen MeetWise: {app_url}/tasks\n\nStop these emails: {unsubscribe_url}\n"
    )
    items = "".join(
        f"<li>{escape(t)} <small>(due {d.isoformat()}{', overdue' if d < today else ''}) &middot; "
        f"{escape(m)}</small></li>"
        for t, d, m in tasks
    )
    html_body = (
        "<p>Tasks due today or overdue:</p>"
        f"<ul>{items}</ul>"
        f'<p><a href="{escape(app_url)}/tasks">Open MeetWise</a></p>'
        '<p style="color:#64748b;font-size:12px">'
        f'<a href="{escape(unsubscribe_url)}">Stop these emails</a></p>'
    )
    return text_body, html_body


async def send_daily_reminders(now: datetime | None = None) -> int:
    if not enabled():
        return 0
    local = (now or datetime.now(UTC)).astimezone(IST)
    if local.hour < SEND_HOUR_IST:
        return 0
    today = local.date()
    app_url = get_settings().cors_origins[0] if get_settings().cors_origins else ""
    async with service_session() as s:
        recipients = (
            await s.execute(
                text("select user_id, email from public.reminder_recipients(:d)"), {"d": today}
            )
        ).all()
    sent = 0
    for user_id, email in recipients:
        async with service_session() as s:
            rows = (
                await s.execute(
                    select(ActionItem.task_text, ActionItem.due_date, Meeting.title)
                    .join(Meeting, Meeting.id == ActionItem.meeting_id)
                    .where(
                        or_(Meeting.user_id == user_id, ActionItem.owner_user_id == user_id),
                        Meeting.is_sample.is_(False),  # ENG-04
                        ActionItem.status != "completed",
                        ActionItem.due_date <= today,
                    )
                    .order_by(ActionItem.due_date)
                    .limit(MAX_TASKS)
                )
            ).all()
        if not rows:
            continue
        url = f"{app_url}/unsubscribe?u={user_id}&t={unsubscribe_token(user_id)}"
        text_body, html_body = digest([(r[0], r[1], r[2]) for r in rows], today, url, app_url)
        try:
            await send_email(email, SUBJECT, text_body, html_body, kind="reminder")
        except EmailError:
            continue
        async with service_session() as s:
            await s.execute(
                text("update public.profiles set last_reminder_on = :d where id = :u"),
                {"d": today, "u": user_id},
            )
        sent += 1
    if sent:
        log.info("reminders sent", extra={"stage": "reminders", "status_code": sent})
    return sent
