"""Public health check (PRD OPS-04): version and dependency status."""

import asyncio

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings
from app.core.db import database_ok

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, object]:
    try:
        db = await asyncio.wait_for(database_ok(), timeout=2)
    except TimeoutError:
        db = False
    settings = get_settings()
    simulated = settings.stt_provider == "fake" or settings.llm_provider == "fake"
    return {
        "status": "ok" if db else "degraded",
        "version": __version__,
        "dependencies": {"database": "ok" if db else "unavailable"},
        # "demo": at least one AI provider is the offline fake (no keys configured).
        "mode": "demo" if simulated else "live",
        # AI-03: the UI shows the free-tier notice when Gemini runs on the free tier.
        "llm_tier": settings.gemini_tier if settings.llm_provider == "gemini" else None,
    }
