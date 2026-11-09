"""MeetWise API entry point: `uvicorn app.main:app`."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import action_items, dashboard, health, meetings
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging, install_request_middleware


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()  # fails fast on invalid production config (TC-30)
    configure_logging()
    app = FastAPI(title="MeetWise API", version=__version__)
    install_error_handlers(app)
    install_request_middleware(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )
    app.include_router(health.router, prefix="/api")
    app.include_router(meetings.router, prefix="/api")
    app.include_router(action_items.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")
    return app


app = create_app()
