"""Renews servers with money that is there (010, FR-921, FR-932, R6).

The provider never renews by itself. We do it 7 days before the end, and only with reserved money.
A purchase that is stuck does not stop this: each server has an open renewal of its own.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from store_builder.core.database import (
    HostingData,
    OrderData,
    PlaceData,
    Record,
    ServerData,
    SignData,
)
from store_builder.hosting.approval import forbidden, with_tax
from store_builder.hosting.base import (
    HostingProvider,
    ProviderAway,
    ProviderRefused,
    Subscription,
    Unclear,
)

logger = logging.getLogger(__name__)
PAUSE = 300.0  # seconds
BEFORE = timedelta(days=7)  # so early a server is renewed
WARN = timedelta(days=10)  # so early somebody looks whether the money is there
AGAIN = timedelta(minutes=1)
LOOKED_FOR = timedelta(minutes=30)
PAYING = timedelta(hours=24)
MOVED = timedelta(days=1)  # at least. A renewal is for a month.
REST = timedelta(hours=6)  # after a no of the provider
SIGN = "renewals"  # also its name in health/status.py
SWITCHED_OFF = "Buying was switched off before the renewal was sent."
DEARER = "The price of the renewal has changed, so nothing was sent."
ALREADY = "The server was renewed already."
REFUSED = "The provider refused the renewal."
NOT_KNOWN = "The provider gave no clear answer, and the end of the server has not moved."
GUESS = "The bill was not told, so this is the full price."


def has_moved(paid: Subscription, order: Record) -> bool:
    """Whether it ends later than before the renewal. Never because a time was saved less exactly,
    or because the provider corrected it by some hours."""
    return paid.ends is not None and paid.ends - order["ends_at"] > MOVED


class Renewer:
    def __init__(
        self,
        orders: OrderData,
        servers: ServerData,
        places: PlaceData,
        hosting: HostingData,
        signs: SignData,
        provider: HostingProvider,
    ) -> None:
        self._orders, self._servers, self._places = orders, servers, places
        self._hosting, self._signs, self._provider = hosting, signs, provider
        self._steps: dict[
            str, Callable[[Record, Subscription, datetime], Awaitable[timedelta | None]]
        ] = {
            "reserved": self._send,
            "sending": self._look_up,
            "paying": self._look_up,
            "unclear": self._look_up,
        }

    async def look(self, now: datetime) -> None:
        """Which servers end soon, and whether each can be renewed."""
        found = {one.id: one for one in await self._provider.subscriptions()}
        worries = []
        for server in await self._servers.with_an_end():
            paid = found.get(server["subscription_id"])
            if paid is None or paid.ends is None:
                continue
            if paid.ends != server.get("paid_until"):
                await self._servers.learn(server["_id"], {"paid_until": paid.ends})
            if paid.renews_itself:
                await self._provider.stop_renewing(paid.id)
            if paid.ends <= now and server["used"] == 0:
                await self._servers.ended(server["_id"])
                continue
            if paid.ends - now > WARN or await self._may_end(server, now):
                continue
            if not await self._renew(server, paid, now, soon=paid.ends - now <= BEFORE):
                worries.append(str(server["_id"]))
        if worries:
            logger.error("a server ends soon and cannot be renewed", extra={"servers": worries})
        await self._signs.leave(SIGN, now, [SIGN] if worries else [])

    async def _may_end(self, server: Record, now: datetime) -> bool:
        """An empty server that nobody needs is not paid for any longer."""
        empty = server["used"] == 0 and server["state"] in ("ready", "draining", "lost")
        return empty and await self._places.missing(now) <= 0

    async def _renew(
        self, server: Record, paid: Subscription, now: datetime, *, soon: bool
    ) -> bool:
        """False if somebody has to do something."""
        if server["state"] == "lost":
            return False  # nothing is paid for a server that is not there
        open_one = await self._orders.open_renewal(server["_id"])
        if open_one:
            return open_one["state"] not in ("waits", "unclear")
        if await self._orders.rests(now, server["_id"]):
            return False  # refused a short time ago
        began = await self._orders.begin_renewal(
            server, paid.renewal_price, now, only_look=not soon
        )
        return began.result == "reserved"

    async def go_on(self, now: datetime) -> None:
        """One step of each open renewal. One that is stuck does not hold up the others."""
        waiting = await self._orders.open_renewals()
        if not waiting:
            return
        found = {one.id: one for one in await self._provider.subscriptions()}
        for one in waiting:
            order = await self._orders.claim(list(self._steps), now, one["open"])
            if order is None:
                continue
            again, about = now, {"order": str(order["_id"]), "state": order["state"]}
            try:
                paid = found.get(order["subscription_id"])
                if paid is None:
                    raise ProviderAway("the provider does not name this subscription")
                again += await self._steps[order["state"]](order, paid, now) or timedelta()
            except ProviderAway as problem:
                again = now + max(AGAIN, timedelta(seconds=problem.after))
                logger.info("a renewal waits", extra={**about, "reason": str(problem)})
            except Exception:
                logger.exception("could not look after a renewal", extra=about)
            finally:
                await self._orders.let_go(order, again)

    async def _send(self, order: Record, paid: Subscription, now: datetime) -> timedelta | None:
        limits = await self._hosting.limits()
        if forbidden(limits):
            await self._orders.give_up(order, "ended", SWITCHED_OFF, now)
        elif has_moved(paid, order):
            await self._orders.give_up(order, "ended", ALREADY, now)  # by the operator
        elif with_tax(paid.renewal_price, limits["tax"]) > order["needed"]:
            await self._orders.give_up(order, "ended", DEARER, now)
        # From here on, it may have been sent. Whoever finds it like this never sends it again.
        elif await self._orders.sending(order, [], now):
            await self._ask(order, {**order, "state": "sending"}, now)
        return None

    async def _ask(self, claimed: Record, order: Record, now: datetime) -> None:
        about = {"order": str(order["_id"])}
        try:
            done = await self._provider.renew(order["subscription_id"])
        except ProviderAway:
            await self._orders.move(order, "reserved", now)  # surely nothing was done
            raise
        except ProviderRefused as problem:
            logger.error("a renewal was refused", extra={**about, "reason": str(problem)})
            await self._orders.give_up(order, "refused", REFUSED, now, REST)
        except Unclear as problem:
            logger.error("a renewal is not clear", extra={**about, "reason": str(problem)})
        else:
            if done.state == "paying" or done.total is None:
                await self._orders.move(order, "paying", now)
            else:
                await self._orders.renewed(order, done.total, now)
                logger.info("a server was renewed", extra=about)

    async def _look_up(self, order: Record, paid: Subscription, now: datetime) -> timedelta | None:
        """Whether the end has moved. That is the only proof, and nothing is sent again."""
        if has_moved(paid, order):
            await self._orders.renewed(order, order["needed"], now, GUESS)
            await self._servers.learn(order["server_id"], {"paid_until": paid.ends})
            return None
        since = now - order["sent_at"]
        longest = {"sending": LOOKED_FOR, "paying": PAYING}.get(order["state"])
        if longest and since > longest:
            await self._orders.move(order, "unclear", now, why=NOT_KNOWN)
        return AGAIN


async def keep_renewing(renewer: Renewer, pause: float = PAUSE) -> None:
    """Runs until it is cancelled. An open renewal goes on, also if nobody can look for others."""
    while True:
        for work in (renewer.look, renewer.go_on):
            try:
                await work(datetime.now(UTC))
            except Exception:
                logger.exception("could not look after the renewals of servers")
        await asyncio.sleep(pause)
