"""Publishes stores that found no place, as soon as there is one (010, FR-917, SC-903).

The owner has pressed "Publish" for exactly this version, so that approval counts. Everything else
is looked at once more, because time has passed. The publication itself is the usual one.
"""

import asyncio
import logging
from datetime import UTC, datetime

from store_builder.core.config import Settings
from store_builder.core.database import NoRoom, PlaceData, Record
from store_builder.core.errors import AppError
from store_builder.deployments.providers import api_address
from store_builder.deployments.service import approve_and_queue
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.trust.checking import need_allowed_store

logger = logging.getLogger(__name__)
PAUSE = 30.0  # seconds


async def publish_who_waits(places: PlaceData, settings: Settings, now: datetime) -> int:
    """In their turn, until no place is left. Returns how many stores are on their way."""
    count = 0
    for one in await places.to_publish():
        about = {"store_id": str(one["publish"]["store_id"])}
        try:
            if not await _publish(places, settings, one, now):
                await places.do_not_publish(one["_id"])
                continue
        except NoRoom:
            break
        except AppError as problem:
            # Such as a product that is not allowed any more. The owner reads it when they press.
            logger.info("a waiting store cannot go online", extra={**about, "code": str(problem)})
            await places.free(one["publish"]["store_id"], only_kept=True)
            await places.do_not_publish(one["_id"])
            continue
        count += 1
        logger.info("a waiting store has its place", extra=about)
    return count


async def _publish(places: PlaceData, settings: Settings, one: Record, now: datetime) -> bool:
    """False if there is nothing to publish any more."""
    wish = one["publish"]
    store = await places.waiting_store(one["_id"], wish["store_id"], now)
    if store is None:
        return False
    # The owner stays on the list until the work is there. So nothing is forgotten in between.
    await places.take(wish["store_id"], MOST_SHOPS, now, kept=True, waits_on=True)
    if not await places.is_on_its_way(wish["store_id"]):
        await need_allowed_store(store)
        await approve_and_queue(
            store, wish["version_id"], one["_id"], "server", api_address(settings)
        )
    await places.end_waiting(one["_id"])
    return True


async def keep_publishing(places: PlaceData, settings: Settings, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            await publish_who_waits(places, settings, datetime.now(UTC))
        except Exception:
            logger.exception("could not publish the stores that wait")
        await asyncio.sleep(pause)
