"""What the worker lends to a job while it runs."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver

from store_builder.core.database import AnswerData
from store_builder.deployments.base import Publisher
from store_builder.images.download import fetch_photo
from store_builder.marketplace.base import MarketplaceSearch
from store_builder.models_gateway.coding import CodingModel
from store_builder.models_gateway.images import ImageModel
from store_builder.models_gateway.seeing import SeeingModel
from store_builder.sandbox.provider import SandboxProvider

# The most text, in tokens, that one job of a kind may use (008, FR-714). It is 3 times what a whole
# new store was measured to use: 15,585. Work on a design is not here, because one design was never
# measured alone, and a guess could stop good ones. For it, only the setting counts until then.
WORDS = 47_000
MOST_TEXT = dict.fromkeys(
    ("create_store", "create_brand", "create_products", "create_samples", "search_products",
     "add_product"),
    WORDS,
)  # fmt: skip


@dataclass(frozen=True)
class Services:
    model: CodingModel
    checkpoints: BaseCheckpointSaver[Any]
    marketplace: MarketplaceSearch
    usage_limit: int = 60_000
    design_usage_limit: int = 250_000  # for a job that changes how a store looks
    search_limit: int = 30  # marketplace calls for each job, because each one costs money
    public_api_url: str = ""
    answers: AnswerData | None = None  # searches of today, and how many were paid for
    images: ImageModel | None = None  # None while pictures are turned off
    seeing: SeeingModel | None = None  # None while nobody looks at photos
    fetch_photo: Callable[[str], Awaitable[bytes]] = fetch_photo
    sandboxes: SandboxProvider | None = None  # where a store is built and checked
    publisher: Publisher | None = None  # the hosting service for finished stores
    publish_pause: float = 4.0  # seconds between questions about a build
    # Seconds to wait after the first and second service error.
    retry_delay: Callable[[int], float] = lambda attempt: 2.0 * 3 ** (attempt - 1)
    # How many requests the model service handles at a time.
    model_turn: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(1))
    image_turn: asyncio.Lock = field(default_factory=asyncio.Lock)

    def most_text(self, kind: str, *, design: bool) -> int:
        """The setting, or less if this kind of work never needs so much."""
        setting = self.design_usage_limit if design else self.usage_limit
        return min(setting, MOST_TEXT.get(kind, setting))
