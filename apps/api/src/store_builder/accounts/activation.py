"""Gives what was paid for, exactly once, and brings stores back (007, FR-607, FR-608).

The only place for both ways to pay, for plans and for extra credits (008). The payment and what was
bought are saved together. With a plan, a note is saved too that its stores have to come back. They
come back afterwards, as often as it needs: if the program stops in
between, the timer goes on. So nothing is opened before the plan has really begun.
"""

import logging
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from store_builder.accounts.plans import bring_back, paid_until
from store_builder.core.config import Settings
from store_builder.core.database import PaymentData, PlanData, Record, Until

logger = logging.getLogger(__name__)


def _until(now: datetime) -> Until:
    return lambda plan, months: paid_until(plan, months, now)


async def confirm_by_hand(
    data: PaymentData, settings: Settings, payment_id: UUID, now: datetime
) -> Record | None:
    """The operator has seen the money. None if this was decided before."""
    done = await data.confirm(payment_id, now, _until(now))
    return await _then(data, settings, done)


async def confirm_checkout(
    data: PaymentData,
    settings: Settings,
    checkout_id: UUID,
    states: Sequence[str],
    found: Record,
    now: datetime,
) -> Record | None:
    """The service has proven it, or the operator has decided. None if it was done before."""
    done = await data.confirm_checkout(checkout_id, states, found, now, _until(now))
    return await _then(data, settings, done)


async def _then(data: PaymentData, settings: Settings, done: Record | None) -> Record | None:
    if done is not None:
        about = {"user_id": done["account_id"], "payment": done["_id"], "buys": data.BUYS}
        logger.info("paid", extra=about)
        if not isinstance(data, PlanData):
            return done  # credits are there at once, and no store waits for them
        try:
            await bring_back(data, settings)
        except Exception:  # the plan has begun, and the timer brings them back
            logger.exception("stores did not come back at once")
    return done
