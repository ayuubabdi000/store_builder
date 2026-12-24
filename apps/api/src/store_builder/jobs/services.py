"""What the worker lends to a job while it runs."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver

from store_builder.marketplace.base import MarketplaceSearch
from store_builder.models_gateway.coding import CodingModel


@dataclass(frozen=True)
class Services:
    model: CodingModel
    checkpoints: BaseCheckpointSaver[Any]
    marketplace: MarketplaceSearch
    usage_limit: int = 60_000
    search_limit: int = 30  # marketplace calls for each job, because each one costs money
    public_api_url: str = ""
    # Seconds to wait after the first and second service error.
    retry_delay: Callable[[int], float] = lambda attempt: 2.0 * 3 ** (attempt - 1)
    # The model service handles one request at a time.
    model_turn: asyncio.Lock = field(default_factory=asyncio.Lock)
