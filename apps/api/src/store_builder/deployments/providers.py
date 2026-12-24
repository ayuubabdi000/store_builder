"""Chooses the hosting service from the settings."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from store_builder.core.config import Settings
from store_builder.deployments.base import Publisher
from store_builder.deployments.fake import FakePublisher
from store_builder.deployments.vercel import VercelPublisher

LOCAL_API = "http://127.0.0.1:8000"


def api_address(settings: Settings) -> str:
    """Where a published store reads its products."""
    return settings.public_api_url.rstrip("/") or LOCAL_API


@asynccontextmanager
async def open_publisher(settings: Settings) -> AsyncIterator[Publisher | None]:
    if settings.deployment_provider == "off":
        yield None
        return
    publisher: FakePublisher | VercelPublisher = FakePublisher()
    if settings.deployment_provider == "vercel":
        if not settings.public_api_url.startswith("https://"):
            raise ValueError("Vercel needs a PUBLIC_API_URL that starts with https://")
        token = settings.vercel_token.get_secret_value()
        publisher = VercelPublisher(token, settings.vercel_team_id)
    try:
        yield publisher
    finally:
        await publisher.close()
