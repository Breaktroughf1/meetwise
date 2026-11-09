"""Public health check (PRD OPS-04): version and dependency status."""

import asyncio

from fastapi import APIRouter

from app import __version__
from app.core.db import database_ok

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, object]:
    try:
        db = await asyncio.wait_for(database_ok(), timeout=2)
    except TimeoutError:
        db = False
    return {
        "status": "ok" if db else "degraded",
        "version": __version__,
        "dependencies": {"database": "ok" if db else "unavailable"},
    }
