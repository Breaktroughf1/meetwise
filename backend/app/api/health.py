"""Public health check (PRD OPS-04)."""

from fastapi import APIRouter

from app import __version__

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Return service status and version. No auth required."""
    return {"status": "ok", "version": __version__}
