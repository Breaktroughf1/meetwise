"""ENG-01 one-click opt-out from reminder emails (no sign-in: the link is signed)."""

import uuid

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core import limits
from app.core.db import service_session
from app.core.errors import AppError
from app.services.reminders import valid_unsubscribe

router = APIRouter(prefix="/reminders", tags=["reminders"])


class Unsubscribe(BaseModel):
    u: uuid.UUID
    t: str = Field(min_length=64, max_length=64)


@router.post("/unsubscribe", status_code=204)
async def unsubscribe(body: Unsubscribe, request: Request) -> None:
    """A POST (from the /unsubscribe page's button), so mail scanners that open links do not
    unsubscribe anyone by accident."""
    client = request.client.host if request.client else "unknown"
    await limits.limiter.acheck(f"unsubscribe:{client}", 30, 3600)
    if not valid_unsubscribe(str(body.u), body.t):
        raise AppError("E-GEN-02", 404)
    async with service_session() as s:
        await s.execute(
            text("update public.profiles set reminders_enabled = false where id = :u"),
            {"u": body.u},
        )
