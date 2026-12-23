"""Creates the API application."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from store_builder.core.config import Settings, get_settings
from store_builder.core.database import connect, is_ready, require_replica_set
from store_builder.core.errors import AppError, install_error_handlers
from store_builder.core.logging import configure_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        client = connect(settings)
        try:
            await require_replica_set(client)
            app.state.mongo = client
            logger.info("api started", extra={"environment": settings.app_env})
            yield
        finally:
            await client.close()

    app = FastAPI(title="Store Builder API", version="0.1.0", lifespan=lifespan)
    install_error_handlers(app)

    @app.get("/health")
    async def health(request: Request) -> dict[str, str]:
        try:
            ready = await is_ready(request.app.state.mongo)
        except Exception:
            logger.exception("database check failed")
            ready = False
        if not ready:
            raise AppError(
                503, "unavailable", "The service is not ready.", "Try again in a moment."
            )
        return {"status": "ok"}

    return app
