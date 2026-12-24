"""Chooses the marketplace search from the settings."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from store_builder.core.config import Settings
from store_builder.marketplace.apish import ApishSearch
from store_builder.marketplace.base import MarketplaceSearch
from store_builder.marketplace.fake import FakeSearch


@asynccontextmanager
async def open_marketplace(settings: Settings) -> AsyncIterator[MarketplaceSearch]:
    if settings.marketplace_provider == "fake":
        yield FakeSearch()
        return
    search = ApishSearch(settings.marketplace_token.get_secret_value(), settings.marketplace_url)
    try:
        yield search
    finally:
        await search.close()
