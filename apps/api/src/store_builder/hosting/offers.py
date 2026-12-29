"""Saves the provider's offers, so that no page needs the key (010, FR-908, NFR-901, R13).

They are for reading and choosing. Before an order, the price is asked for once more.
"""

import asyncio
import logging
from dataclasses import asdict
from datetime import UTC, datetime

from store_builder.core.database import HostingData
from store_builder.health.outside import Outside
from store_builder.hosting.base import HostingProvider, ProviderAway, ProviderRefused

logger = logging.getLogger(__name__)
EVERY = 3_600.0  # seconds
SOON = 600.0  # after a failure


async def save_offers(provider: HostingProvider, data: HostingData, now: datetime) -> None:
    """All or nothing. If something does not come, the old ones stay, and get older."""
    offers = await provider.offers()
    centers, templates = await provider.data_centers(), await provider.templates()
    await data.save_offers(
        {
            "at": now,
            "offers": [asdict(one) for one in offers],
            "data_centers": [{"id": number, "name": name} for number, name in centers.items()],
            "templates": [{"id": number, "name": name} for number, name in templates.items()],
        }
    )


async def keep_offers(provider: HostingProvider, data: HostingData, outside: Outside) -> None:
    """Runs until it is cancelled."""
    while True:
        pause = EVERY
        try:
            await save_offers(provider, data, datetime.now(UTC))
            outside.good("hosting")
        except ProviderAway as problem:
            pause = max(SOON, problem.after)
            outside.bad("hosting")
            logger.warning("the hosting provider is away", extra={"reason": str(problem)})
        except ProviderRefused as problem:
            outside.bad("hosting")
            logger.error("the hosting provider refuses us", extra={"reason": str(problem)})
        except Exception:
            pause = SOON
            logger.exception("could not save the offers")
        await asyncio.sleep(pause)
