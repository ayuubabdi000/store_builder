"""Deletes what shoppers left behind (NFR-005).

A shopper's name and email address go after 30 days, and the order stays without them. The
database deletes expired carts by itself (migration 0011).
"""

import asyncio
import logging
from datetime import UTC, datetime

from store_builder.core.database import RetentionData

logger = logging.getLogger(__name__)
PAUSE = 60 * 60.0  # seconds


async def forget_old_shoppers(data: RetentionData, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            if forgotten := await data.forget_shoppers(datetime.now(UTC)):
                logger.info("old shopper details deleted", extra={"orders": forgotten})
            await data.settle_finished()
            await data.costs.write_missing(datetime.now(UTC))
        except Exception:  # tried again an hour later
            logger.exception("could not delete old shopper details")
        await asyncio.sleep(pause)
