"""Standalone worker process: `python -m app.worker` (the Docker stack's `worker` service)."""

import asyncio
import signal

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.observability import init_sentry
from app.worker.runner import Worker


async def main() -> None:
    settings = get_settings()
    configure_logging()
    init_sentry(settings.sentry_dsn.get_secret_value(), settings.app_env, "worker")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)  # finish cleanly; in-flight jobs are released
    await Worker(settings).run(stop)


if __name__ == "__main__":
    asyncio.run(main())
