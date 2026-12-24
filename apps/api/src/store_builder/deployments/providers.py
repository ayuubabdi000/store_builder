"""Chooses the hosting service from the settings."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from store_builder.core.config import Settings
from store_builder.core.database import HostedData
from store_builder.deployments.base import Publisher
from store_builder.deployments.fake import FakePublisher
from store_builder.deployments.server import ServerPublisher

LOCAL_API = "http://127.0.0.1:8000"


def api_address(settings: Settings) -> str:
    """Where a published store reads its products, if it runs outside this server."""
    return settings.public_api_url.rstrip("/") or LOCAL_API


@asynccontextmanager
async def open_publisher(settings: Settings, hosted: HostedData) -> AsyncIterator[Publisher | None]:
    if settings.deployment_provider == "off":
        yield None
        return
    publisher: FakePublisher | ServerPublisher = FakePublisher()
    if settings.deployment_provider == "server":
        publisher = ServerPublisher(hosted, settings)
    try:
        yield publisher
    finally:
        await publisher.close()
