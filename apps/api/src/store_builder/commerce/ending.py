"""Ends real orders that nobody paid in time, and frees their pieces (005, FR-419)."""

import asyncio
import logging
from datetime import UTC, datetime

from store_builder.commerce.order_steps import end_unpaid
from store_builder.core.database import RetentionData, RuleData
from store_builder.trust.checking import check_after_change

logger = logging.getLogger(__name__)
PAUSE = 60.0  # seconds


async def end_due(data: RetentionData, now: datetime) -> int:
    """Safe to repeat after a stop at any place. Returns how many it ended."""
    ended = 0
    for store, order_id in await data.unpaid(now):
        try:
            ended += await end_unpaid(store, order_id, now)
        except Exception:  # the others do not have to wait for this one
            logger.exception("could not end an unpaid order", extra={"order_id": order_id})
    return ended


async def look_after_changed_rules(rules: RuleData) -> None:
    """Looks at every store online once after a rule has changed (006, FR-501)."""
    change, stores = await rules.to_look_at()
    for store in stores:
        try:
            await check_after_change(store)
        except Exception:  # the others do not have to wait for this one
            logger.exception("could not check a store", extra={"store_id": store.store_id})
    if stores:
        await rules.looked(change)


async def end_unpaid_orders(data: RetentionData, *, mail: bool, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            if ended := await end_due(data, datetime.now(UTC)):
                logger.info("unpaid orders ended", extra={"orders": ended})
            await look_after_changed_rules(data.rules)
            if not mail:
                # Otherwise old ones would be sent on the day that somebody connects a service.
                await data.drop_order_messages()
        except Exception:  # tried again a minute later
            logger.exception("could not look for unpaid orders")
        await asyncio.sleep(pause)
