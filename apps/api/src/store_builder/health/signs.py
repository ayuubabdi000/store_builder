"""Each program says at regular times that it is alive (FR-315)."""

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime

from store_builder.core.database import SignData

logger = logging.getLogger(__name__)
PAUSE = 20.0  # seconds


async def keep_signs(
    signs: SignData,
    name: str,
    trouble: Callable[[], list[str]] = lambda: [],
    pause: float = PAUSE,
) -> None:
    """Runs until it is cancelled."""
    while True:
        try:
            await signs.leave(name, datetime.now(UTC), trouble())
        except Exception:
            logger.exception("could not leave a sign")
        await asyncio.sleep(pause)
