"""Asks the payment service about open payments, and gives what was bought when one is proven (007).

A message only makes this look sooner. So a lost, repeated, or false one changes nothing.
"""

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from store_builder.accounts.activation import confirm_checkout
from store_builder.accounts.plans import bring_back
from store_builder.core.config import Settings
from store_builder.core.database import (
    AccessData,
    CheckoutData,
    Database,
    PaymentData,
    PlanData,
    PurchaseData,
    Record,
    SignData,
)
from store_builder.payments.base import (
    PaymentMissing,
    PaymentsAway,
    PaymentService,
    PaymentsRefused,
)
from store_builder.payments.service import arrived, compare

logger = logging.getLogger(__name__)
PAUSE = 5.0  # seconds between looks at our own list
TAKEN = timedelta(minutes=1)  # until somebody else may ask about the same one
AGAIN = {
    "open": timedelta(minutes=1),
    "seen": timedelta(seconds=30),
    "short": timedelta(minutes=5),
}
LATER = timedelta(minutes=5)  # after a refusal, which goes on until somebody changes something
MISSING = timedelta(hours=1)
REST = timedelta(hours=25)  # they give 24 hours after the end for a missing rest
FROM = ("open", "seen", "short", "ended", "unclear")  # from here a payment can become paid
SIGN = "payments"


@dataclass(frozen=True)
class Desk:
    """One thing that is sold: the pages for paying, and what a proven payment gives."""

    checkouts: CheckoutData
    payments: PaymentData


def desks(database: Database) -> list[Desk]:
    return [
        Desk(CheckoutData(database), PlanData(database)),
        Desk(CheckoutData(database, "credits"), PurchaseData(database)),
    ]


class Watch:
    def __init__(
        self,
        service: PaymentService,
        desks: Sequence[Desk],
        access: AccessData,
        signs: SignData,
        settings: Settings,
    ) -> None:
        self._service, self._desks = service, desks
        self._access, self._signs, self._settings = access, signs, settings

    async def look(self, now: datetime | None = None) -> bool:
        """Looks at one that is due. False if there is none."""
        now = now or datetime.now(UTC)
        for desk in self._desks:
            if one := await desk.checkouts.next_due(now, now + TAKEN):
                await self._look_at(desk, one, now)
                return True
        return False

    async def _look_at(self, desk: Desk, one: Record, now: datetime) -> None:
        about = {"checkout_id": one["_id"], "payment": one["payment_id"]}
        try:
            seen = await self._service.read(one["payment_id"])
        except PaymentMissing:
            await self._missing(desk, one, now)
            return
        except PaymentsAway as problem:
            logger.warning("payment service away", extra={**about, "reason": str(problem)})
            wait = max(timedelta(seconds=problem.after), TAKEN)
            await desk.checkouts.saw(one, {}, now + wait, now)
            return
        except PaymentsRefused as problem:
            logger.error("payment service refused", extra={**about, "reason": str(problem)})
            await desk.checkouts.saw(one, {}, now + LATER, now)
            await self._signs.leave(SIGN, now, [SIGN])
            return
        await self._signs.leave(SIGN, now, [])
        verdict = compare(one, seen)
        if verdict.state == "paid":
            await self._paid(desk, one, arrived(seen), now)
            return
        state = verdict.state or one["state"]
        # A page that was left for another choice stays left, but it is watched.
        if state == "open" and one["state"] != "open":
            state = one["state"]
        fields = {**arrived(seen), "state": state}
        if verdict.why:
            fields["why"] = verdict.why
        next_look: datetime | None = now + AGAIN.get(verdict.state or "open", TAKEN)
        if verdict.state in ("ended", "unclear"):
            next_look = None  # only a new message begins again
        elif now > one["expires_at"] + REST:
            fields |= {"state": "unclear", "why": "rest_missing"} if state == "short" else {}
            next_look = None
        if state != one["state"]:
            logger.info("payment", extra={**about, "state": state, "reason": verdict.why})
        await desk.checkouts.saw(one, fields, next_look, now)

    async def _missing(self, desk: Desk, one: Record, now: datetime) -> None:
        if now - one["created_at"] < MISSING:
            return await desk.checkouts.saw(one, {}, now + LATER, now)
        money = one["state"] in ("seen", "short", "unclear")
        fields = {"state": "unclear", "why": "gone"} if money else {"state": "ended"}
        await desk.checkouts.saw(one, fields, None, now)

    async def _paid(self, desk: Desk, one: Record, found: Record, now: datetime) -> None:
        done = await confirm_checkout(desk.payments, self._settings, one["_id"], FROM, found, now)
        if done is None:
            return  # somebody else was faster, or the account is gone
        user = await self._access.user({"_id": one["account_id"]})
        if user and self._settings.mail_provider != "off":
            await self._access.tell(f"{desk.payments.BUYS}_confirmed", user["email"], user["_id"])

    async def run(self, pause: float = PAUSE) -> None:
        """Runs in the worker until it is cancelled."""
        while True:
            try:
                while await self.look():
                    pass
                for desk in self._desks:
                    if isinstance(desk.payments, PlanData):
                        await bring_back(desk.payments, self._settings)
            except Exception:  # the one that was taken is due again in a minute
                logger.exception("could not look at payments")
            await asyncio.sleep(pause)
