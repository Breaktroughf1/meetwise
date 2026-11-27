"""MeetWise API entry point: `uvicorn app.main:app`."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import (
    action_items,
    admin,
    dashboard,
    health,
    me,
    meetings,
    reminders,
    search,
    sharing,
    templates,
    waitlist,
    workspaces,
)
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.limits import BodySizeLimitMiddleware
from app.core.logging import configure_logging, install_request_middleware
from app.core.observability import init_sentry


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Start the in-process job worker when enabled (single-service deploys). The Docker stack
    runs the worker as its own service instead (WORKER_ENABLED=false here)."""
    from app.services.processing import prune_rate_limits
    from app.worker.runner import Worker

    try:
        await prune_rate_limits()
    except Exception as exc:  # the API must still start if the DB is briefly unavailable
        logging.getLogger("meetwise").warning(
            "rate-limit prune skipped", extra={"error_type": type(exc).__name__}
        )
    stop = asyncio.Event()
    worker_task = asyncio.create_task(Worker().run(stop)) if get_settings().worker_enabled else None
    try:
        yield
    finally:
        stop.set()
        if worker_task:
            await worker_task


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()  # fails fast on invalid production config (TC-30)
    configure_logging()
    init_sentry(settings.sentry_dsn.get_secret_value(), settings.app_env, __version__)
    production = settings.hardened  # staging and production (no API explorer, HSTS)
    app = FastAPI(
        title="MeetWise API",
        version=__version__,
        lifespan=lifespan,
        # No public API explorer in production (audit SA-04).
        docs_url="/docs" if settings.docs_enabled and not production else None,
        redoc_url="/redoc" if settings.docs_enabled and not production else None,
        openapi_url="/openapi.json" if settings.docs_enabled and not production else None,
    )
    install_error_handlers(app)
    install_request_middleware(app, production=production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )
    # Outermost: reject oversized bodies before anything parses them (audit SA-02).
    app.add_middleware(BodySizeLimitMiddleware, upload_mb=settings.max_upload_mb)
    app.include_router(health.router, prefix="/api")
    app.include_router(meetings.router, prefix="/api")
    app.include_router(action_items.router, prefix="/api")
    app.include_router(action_items.tasks_router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")
    app.include_router(me.router, prefix="/api")
    app.include_router(workspaces.router, prefix="/api")
    app.include_router(search.router, prefix="/api")
    app.include_router(sharing.router, prefix="/api")
    app.include_router(reminders.router, prefix="/api")
    app.include_router(waitlist.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(templates.router, prefix="/api")
    app.include_router(workspaces.invites_router, prefix="/api")
    return app


app = create_app()
