"""Whether one more owner finds room, and which payment would make some (010, FR-908, FR-909).

Nobody is asked for money that would bring them no place. The places themselves are in PlaceData
of core/database.py, and the right to spend is in hosting/approval.py.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from store_builder.core.config import Settings
from store_builder.core.database import HostingData, OrderData, PlaceData, Record
from store_builder.hosting.approval import best_offer, forbidden
from store_builder.hosting.capacity import reserved_in
from store_builder.hosting.money import share_of
from store_builder.sandbox.provider import MOST_SHOPS

logger = logging.getLogger(__name__)
UPFRONT = range(3, 7)  # months that somebody may pay in advance for a new server
PAUSE = 60.0  # seconds
TELLS_AGAIN = timedelta(days=7)  # the operator, about one owner who wants reserved power


@dataclass(frozen=True)
class Room:
    room: Literal["free", "upfront", "none"]
    every_plan: bool = True  # plans are sold as if there were no question
    lacks: int = 0  # what customers' money lacks for a server, in cents
    share: int = 0  # percent of a payment that counts for it

    def allows(self, plan: Record) -> bool:
        """Whether this plan may be paid for now."""
        if self.every_plan:
            return True
        if self.room != "upfront" or plan["currency"] != "USD" or plan["months"] not in UPFRONT:
            return False
        return share_of(plan["price_minor"], self.share) >= self.lacks


@dataclass(frozen=True)
class Rooms:
    """Answers for one owner at a time."""

    places: PlaceData
    hosting: HostingData
    orders: OrderData
    settings: Settings

    async def for_owner(self, account_id: UUID, *, has_plan: bool, now: datetime) -> Room:
        """`has_plan` is a plan that is not over. Paying for longer must never depend on room."""
        if self.settings.deployment_provider != "server" or has_plan:
            return Room("free")
        # The places are counted anew first, and only then is it known who has one.
        missing = await self.places.missing(now, MOST_SHOPS)
        if missing < 0 or await self.places.has_one(account_id):
            return Room("free")
        if self.settings.hosting_provider == "off":
            return Room("none")  # to read, while plans are sold as before (NFR-905)
        return await self._with_a_server(now)

    async def for_power(
        self, account_id: UUID | None, plan: Record | None, offer: Record, now: datetime
    ) -> bool:
        """Whether the reserved power of this offer is really there (015, FR-1416). `plan` is the
        one that runs. Paying for longer must never depend on room."""
        if self.settings.deployment_provider != "server":
            return False
        more = offer.get("reserved", 0) - (reserved_in(plan, now) if plan else 0)
        return more <= 0 or await self.places.room_to_reserve(
            now, MOST_SHOPS, more, account_id, fresh=account_id is not None
        )

    async def _with_a_server(self, now: datetime) -> Room:
        """Everything that needs the operator's yes counts as not possible. Otherwise somebody
        would pay for a promise that is not ours to make."""
        none = Room("none", every_plan=False)
        limits, saved = await self.hosting.limits(), await self.hosting.offers(now)
        if saved is None or forbidden(limits):
            return none
        best = best_offer(limits, saved["offers"])
        lacks = await self.orders.lacks(*best, now) if best else None
        if lacks is None:
            return none
        return Room("upfront", every_plan=False, lacks=lacks, share=limits["share"])


async def tell_who_waits(places: PlaceData, now: datetime, mail: bool) -> int:
    """Everybody who wants to know that there is room, once. Those who have paid come first."""
    return await places.tell_waiting(now, mail) if await places.missing(now) < 0 else 0


async def keep_telling(places: PlaceData, mail: bool, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            if told := await tell_who_waits(places, datetime.now(UTC), mail):
                logger.info("there is room again", extra={"told": told})
        except Exception:
            logger.exception("could not tell who waits for room")
        await asyncio.sleep(pause)
