"""Analytics dashboard API (M8). Only users listed in ADMIN_USER_IDS; everyone else gets 404, as
for any resource they cannot see. Aggregates only (services/metrics.py)."""

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.core.config import get_settings
from app.core.db import get_user_session
from app.core.errors import not_found
from app.core.limits import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.services.metrics import compute_metrics

router = APIRouter(prefix="/admin", tags=["admin"])


def is_admin(user: CurrentUser) -> bool:
    return str(user.id).lower() in get_settings().admin_ids


@router.get(
    "/metrics",
    dependencies=[
        Depends(get_user_session, scope="function"),
        Depends(rate_limit("admin_metrics", 120, 3600)),
    ],
)
async def metrics(
    days: int = Query(default=30, ge=7, le=180),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    if not is_admin(user):
        raise not_found()
    return await compute_metrics(days)
