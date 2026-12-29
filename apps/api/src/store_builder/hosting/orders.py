"""Buys a server when one is needed, step by step (010, FR-911 to FR-914, FR-916, FR-930).

Each step is saved before the next one begins, so the worker can stop anywhere. The one step that
spends money is written down before it is sent, and is never sent twice. The new server is tested
like one that was added by hand, in hosting/adding.py.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address
from uuid import UUID, uuid4

from store_builder.core.config import Settings
from store_builder.core.database import HostingData, OrderData, PlaceData, Record, ServerData
from store_builder.hosting.approval import best_offer, forbidden, server_cost, with_tax
from store_builder.hosting.base import (
    Done,
    HostingProvider,
    Offer,
    ProviderAway,
    ProviderRefused,
    Purchase,
    Unclear,
)
from store_builder.hosting.capacity import places_of
from store_builder.hosting.script import PORT, script_for
from store_builder.sandbox.door import DoorClosed, secrets_of

logger = logging.getLogger(__name__)
PAUSE = 20.0  # seconds between looks
AGAIN = 60.0  # seconds after a question without an answer
MUCH_LATER = 600.0  # after a no that somebody has to look at
SWITCHED_OFF = "Buying was switched off before it was sent."
DEARER = "The price has changed since it was read, so nothing was sent."
REFUSED = "The provider refused the order."
NOT_KNOWN = "The provider gave no clear answer, so it is not known whether a server was bought."


class Buyer:
    def __init__(
        self,
        orders: OrderData,
        servers: ServerData,
        places: PlaceData,
        hosting: HostingData,
        provider: HostingProvider,
        settings: Settings,
    ) -> None:
        self._orders, self._servers, self._places = orders, servers, places
        self._hosting, self._provider, self._settings = hosting, provider, settings
        # What happens next in each state. In every other one, nothing is asked of the provider:
        # it waits for the operator, or for an answer that has to be looked up.
        self._steps: dict[str, Callable[[Record, datetime], Awaitable[None]]] = {
            "reserved": self._send,
            "bought": self._protect,
            "setting_up": self._follow,
            "testing": self._follow,
        }

    async def look_for_need(self, now: datetime) -> None:
        """Begins an order if owners who have paid find no place. OrderData decides whether it
        may be paid."""
        if await self._places.missing(now) <= 0:
            return
        limits, saved = await self._hosting.limits(), await self._hosting.offers(now)
        if saved is None or forbidden(limits):
            return
        best = best_offer(limits, saved["offers"])
        if best is None:
            logger.warning("a server is needed, and nothing on the list is offered")
            return
        try:
            self._script(uuid4(), 1)
        except (DoorClosed, ValueError) as problem:
            # Before any money is reserved, because nobody could set up such a server.
            logger.error("a server is needed, and a setting is wrong", extra={"reason": problem})
            return
        wanted, offer = best
        began = await self._orders.begin(wanted, offer, now)
        if began.order:
            about = {"order": str(began.order["_id"]), "result": began.result}
            logger.info("a server is needed", extra=about)

    async def go_on(self, now: datetime) -> None:
        """One step of the open purchase, if there is one."""
        order = await self._orders.claim(list(self._steps), now)
        if order is None:
            return
        about, again = {"order": str(order["_id"]), "state": order["state"]}, now
        try:
            await self._steps[order["state"]](order, now)
        except ProviderAway as problem:
            again = now + timedelta(seconds=max(AGAIN, problem.after))
            logger.info("the provider is away", extra={**about, "reason": str(problem)})
        except ProviderRefused as problem:
            again = now + timedelta(seconds=MUCH_LATER)
            logger.error("the provider refuses a step", extra={**about, "reason": str(problem)})
        finally:
            await self._orders.let_go(order, again)

    async def _send(self, order: Record, now: datetime) -> None:
        """The money is reserved. Everything is looked at once more, and then it is bought."""
        limits = await self._hosting.limits()
        if forbidden(limits):
            await self._orders.give_up(order, "ended", SWITCHED_OFF, now)
            return
        offers = await self._provider.offers()
        offer = next((one for one in offers if one.item_id == order["item_id"]), None)
        if offer is None or server_cost(offer, limits["tax"]) > order["needed"]:
            # Otherwise the same old price would begin the next order.
            await self._hosting.save_prices(offers)
            await self._orders.give_up(order, "ended", DEARER, now)
            return
        known = [str(one.id) for one in await self._provider.servers()]
        known += [one.id for one in await self._provider.subscriptions()]
        most = self._places_on(offer.memory_mb, limits)
        try:
            script = await self._provider.add_script(
                order["hostname"], self._script(order["_id"], most)
            )
        except ProviderRefused as problem:
            await self._refused(order, problem, now)
            return
        purchase = Purchase(
            item_id=order["item_id"],
            template_id=order["template_id"],
            data_center_id=order["data_center_id"],
            hostname=order["hostname"],
            script_id=script,
        )
        # From here on, it may have been sent. Whoever finds it like this never sends it again.
        if not await self._orders.sending(order, known, now):
            return
        order = {**order, "state": "sending"}
        try:
            done = await self._provider.buy(purchase)
        except ProviderAway:
            await self._orders.move(order, "reserved", now)  # surely nothing was done
            raise
        except ProviderRefused as problem:
            await self._refused(order, problem, now)
        except Unclear as problem:
            reason = {"order": str(order["_id"]), "reason": str(problem)}
            logger.error("it is not known whether a server was bought", extra=reason)
            await self._orders.move(order, "unclear", now, why=NOT_KNOWN)
        else:
            await self._bought(order, done, offer, limits, now)

    async def _refused(self, order: Record, problem: ProviderRefused, now: datetime) -> None:
        reason = {"order": str(order["_id"]), "reason": str(problem)}
        logger.error("an order was refused", extra=reason)
        await self._orders.give_up(order, "refused", REFUSED, now)

    async def _bought(
        self, order: Record, done: Done, offer: Offer, limits: Record, now: datetime
    ) -> None:
        """Saved at once, and before anything else is asked: we have paid."""
        subscription = {"subscription_id": done.subscription_id} if done.subscription_id else {}
        if done.state == "paying":
            await self._orders.move(order, "paying", now, **subscription)
            return
        machine = done.machine
        if machine is None or done.total is None:
            await self._orders.move(order, "unclear", now, why=NOT_KNOWN, **subscription)
            return
        server: Record = {
            "_id": order["_id"],  # so the secret in its script was known before
            "state": "setting_up",
            "name": order["hostname"],
            "provider_id": machine.id,
            "memory_mb": machine.memory_mb,
            "disk_mb": machine.disk_mb,
            "cpus": machine.cpus,
            "most": places_of(machine.memory_mb, limits["most_places"]),
            "used": 0,
            "monthly": with_tax(order["price"], limits["tax"]) // offer.months,
            "created_at": now,
            **subscription,
        }
        if machine.address:
            server["address"] = f"{machine.address}:{PORT}"
        await self._orders.bought(order, done.total, server, now)
        logger.info("a server was bought", extra={"order": str(order["_id"])})

    async def _protect(self, order: Record, now: datetime) -> None:
        """Only we renew it, and only the main server gets in. Safe to repeat."""
        machine = await self._provider.server(order["provider_id"])
        if machine.address is None:
            raise ProviderAway("the new server has no address yet")
        known: Record = {"address": f"{machine.address}:{PORT}"}
        if number := order.get("subscription_id"):
            await self._provider.stop_renewing(number)
            ends = {one.id: one.ends for one in await self._provider.subscriptions()}
            if end := ends.get(number):
                known["paid_until"] = end
        await self._provider.close_doors(machine.id, self._settings.hosting_address)
        await self._servers.learn(order["_id"], known)
        await self._orders.move(order, "setting_up", now)

    async def _follow(self, order: Record, now: datetime) -> None:
        """The test of a new server decides, and not the order."""
        state = await self._servers.state(order["_id"])
        if state == "testing" and order["state"] != "testing":
            await self._orders.move(order, "testing", now)
        elif state in ("ready", "draining"):
            await self._provider.drop_script(order["hostname"])  # it holds the server's secret
            await self._orders.move(order, "done", now)
            logger.info("a new server can be used", extra={"order": str(order["_id"])})

    def _places_on(self, memory_mb: int | None, limits: Record) -> int:
        """If nobody knows the size, its own Runner allows the most. ServerData still counts by
        the real one."""
        most: int = limits["most_places"]
        return most if memory_mb is None else places_of(memory_mb, most)

    def _script(self, server_id: UUID, most: int) -> str:
        """Raises DoorClosed or ValueError if a setting is missing or makes no sense."""
        root = self._settings.hosting_secret.get_secret_value()
        return script_for(
            secret=secrets_of(root, str(server_id))[0],
            main=IPv4Address(self._settings.hosting_address),
            version=self._settings.hosting_version,
            most=most,
        )


def may_buy(provider: HostingProvider) -> bool:
    """Only the pretended provider, until the rest is built and tried.

    What becomes of a lost answer (T853) and the operator's buttons (T854) are missing, and the
    first real purchase is made together with the operator (T871).
    """
    return provider.name == "pretend"


async def keep_buying(buyer: Buyer, pause: float = PAUSE) -> None:
    """Runs until it is cancelled. An open order goes on, also if nobody can look for a need."""
    while True:
        for work in (buyer.look_for_need, buyer.go_on):
            try:
                await work(datetime.now(UTC))
            except Exception:
                logger.exception("could not look after the orders for servers")
        await asyncio.sleep(pause)
