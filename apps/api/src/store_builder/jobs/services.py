"""What the worker lends to a job while it runs."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver

from store_builder.deployments.base import Publisher
from store_builder.images.download import fetch_photo
from store_builder.marketplace.base import MarketplaceSearch
from store_builder.models_gateway.coding import CodingModel
from store_builder.models_gateway.images import ImageModel
from store_builder.sandbox.provider import SandboxProvider


@dataclass(frozen=True)
class Services:
    model: CodingModel
    checkpoints: BaseCheckpointSaver[Any]
    marketplace: MarketplaceSearch
    usage_limit: int = 60_000
    design_usage_limit: int = 250_000  # for a job that changes how a store looks
    search_limit: int = 30  # marketplace calls for each job, because each one costs money
    public_api_url: str = ""
    images: ImageModel | None = None  # None while pictures are turned off
    fetch_photo: Callable[[str], Awaitable[bytes]] = fetch_photo
    sandboxes: SandboxProvider | None = None  # where a store is built and checked
    publisher: Publisher | None = None  # the hosting service for finished stores
    publish_pause: float = 4.0  # seconds between questions about a build
    # Seconds to wait after the first and second service error.
    retry_delay: Callable[[int], float] = lambda attempt: 2.0 * 3 ** (attempt - 1)
    # The model service handles one request at a time.
    model_turn: asyncio.Lock = field(default_factory=asyncio.Lock)
    image_turn: asyncio.Lock = field(default_factory=asyncio.Lock)
