"""Outgoing email (ENG-01 reminders, TEAM-01 invitations): SMTP for local Mailpit, the Resend
HTTP API in the cloud (PLAN-01 Q3), or none. Logs only the message kind and outcome, never
addresses or content."""

import asyncio
import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import Settings, get_settings

log = logging.getLogger("meetwise.email")


class EmailError(Exception):
    pass


def enabled(settings: Settings | None = None) -> bool:
    return (settings or get_settings()).email_provider != "none"


async def send_email(to: str, subject: str, text: str, html: str, *, kind: str) -> bool:
    """Returns False when email is turned off; raises EmailError when sending fails."""
    settings = get_settings()
    if settings.email_provider == "none":
        return False
    try:
        if settings.email_provider == "resend":
            async with httpx.AsyncClient(timeout=15) as client:
                res = await client.post(
                    "https://api.resend.com/emails",
                    headers={
                        "Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}"
                    },
                    json={
                        "from": settings.email_from,
                        "to": [to],
                        "subject": subject,
                        "text": text,
                        "html": html,
                    },
                )
            if res.status_code >= 300:
                raise EmailError(f"resend HTTP {res.status_code}")
        else:
            msg = EmailMessage()
            msg["From"], msg["To"], msg["Subject"] = settings.email_from, to, subject
            msg.set_content(text)
            msg.add_alternative(html, subtype="html")

            def _send() -> None:
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
                    smtp.send_message(msg)

            await asyncio.to_thread(_send)
    except EmailError:
        log.warning("email failed", extra={"stage": kind})
        raise
    except Exception as exc:
        log.warning("email failed", extra={"stage": kind, "error_type": type(exc).__name__})
        raise EmailError(type(exc).__name__) from exc
    log.info("email sent", extra={"stage": kind})
    return True
