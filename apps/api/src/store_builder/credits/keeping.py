"""Opens and ends purses in time, and compares all sums (008, FR-705, FR-708)."""

import asyncio
import logging
from datetime import UTC, datetime

from store_builder.core.database import CreditData, SignData

logger = logging.getLogger(__name__)
PAUSE = 3600.0  # seconds. Whoever looks at their credits does not wait for this.
SIGN = "credits"


async def look(data: CreditData, signs: SignData, now: datetime) -> dict[str, int]:
    due = await data.due(now)
    for account_id in due:
        await data.read(account_id, now)
    wrong = await data.wrong_sums()
    # An alarm for the operator. Nothing is ever corrected by itself.
    if wrong:
        logger.error("credits do not add up", extra={"accounts": [str(one) for one in wrong[:20]]})
    await signs.leave(SIGN, now, [SIGN] if wrong else [])
    return {"looked_at": len(due), "wrong": len(wrong)}


async def keep_credits(data: CreditData, signs: SignData, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            done = await look(data, signs, datetime.now(UTC))
            if any(done.values()):
                logger.info("credits looked at", extra=done)
        except Exception:  # tried again an hour later
            logger.exception("could not look at the credits")
        await asyncio.sleep(pause)
