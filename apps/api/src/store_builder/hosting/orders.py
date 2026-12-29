"""Buys a server when one is needed, step by step (010, FR-911 to FR-914, FR-916, FR-930).

Each step is saved before the next one begins, so the worker can stop anywhere. The one step that
spends money is written down before it is sent, and is never sent twice. The new server is tested
like one that was added by hand, in hosting/adding.py.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address
from uuid import UUID, uuid4

from store_builder.core.config import Settings
from store_builder.core.database import HostingData, OrderData, PlaceData, Record, ServerData
from store_builder.hosting.approval import best_offer, forbidden, server_cost, with_tax
from store_builder.hosting.base import (
    HostingProvider,
    Machine,
    Offer,
    ProviderAway,
    ProviderRefused,
    Purchase,
    Unclear,
)
from store_builder.hosting.capacity import MOST_PLACES, places_of
from store_builder.hosting.script import PORT, script_for
from store_builder.sandbox.door import DoorClosed, secrets_of

logger = logging.getLogger(__name__)
PAUSE = 20.0  # seconds between looks
AGAIN = 60.0  # seconds after a question without an answer
MUCH_LATER = 600.0  # after a no that somebody has to look at
LOOKED_FOR = timedelta(minutes=30)  # for a lost answer, before the operator is asked (R3)
PAYING = timedelta(hours=24)  # for a payment on its way
SETTING_UP = timedelta(hours=1)
MOST_SETUPS = 3  # FR-915
REST = timedelta(hours=1)  # after a no, before the same need is asked for again
SWITCHED_OFF = "Buying was switched off before it was sent."
DEARER = "The price has changed since it was read, so nothing was sent."
REFUSED = "The provider refused the order."
NOT_KNOWN = "The provider gave no clear answer, so it is not known whether a server was bought."
NOT_PAID = "The payment was on its way for a day, and no server appeared."
GUESS = "The bill was not told, so this is the full price."
SILENT = "The new server has not answered for an hour."
NO_SUCH = "The provider has no server with this number."
TOO_SMALL = "The new server has less memory than was bought."
NOT_SET_UP = "Setting up the new server has failed three times."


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
        # What happens next in each state, and how long nothing has to be done afterwards. Only
        # `reserved` ever sends an order. An order that `waits` is for the operator alone.
        self._steps: dict[str, Callable[[Record, datetime], Awaitable[timedelta | None]]] = {
            "reserved": self._send,
            "sending": self._look,
            "paying": self._look,
            "unclear": self._look,
            "bought": self._protect,
            "setting_up": self._follow,
            "testing": self._follow,
            "needs_owner": self._follow,
        }

    async def look_for_need(self, now: datetime) -> None:
        """Begins an order if owners who have paid find no place. OrderData decides whether it
        may be paid."""
        if await self._places.missing(now) <= 0 or await self._orders.rests(now):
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
        await self._tidy()
        order = await self._orders.claim(list(self._steps), now)
        if order is None:
            return
        about, again = {"order": str(order["_id"]), "state": order["state"]}, now
        try:
            again += await self._steps[order["state"]](order, now) or timedelta()
        except ProviderAway as problem:
            again = now + timedelta(seconds=max(AGAIN, problem.after))
            logger.info("the provider is away", extra={**about, "reason": str(problem)})
        except ProviderRefused as problem:
            again = now + timedelta(seconds=MUCH_LATER)
            logger.error("the provider refuses a step", extra={**about, "reason": str(problem)})
        finally:
            await self._orders.let_go(order, again)

    async def _tidy(self) -> None:
        """Takes away the script of an order that is over, because it holds a server's secret."""
        order = await self._orders.old_script()
        if order is None:
            return
        try:
            await self._provider.drop_script(order["hostname"])
        except (ProviderAway, ProviderRefused) as problem:
            logger.info("an old script is still there", extra={"reason": str(problem)})
            return
        await self._orders.no_script(order)

    async def _send(self, order: Record, now: datetime) -> timedelta | None:
        """The money is reserved. Everything is looked at once more, and then it is bought."""
        limits = await self._hosting.limits()
        if forbidden(limits):
            await self._orders.give_up(order, "ended", SWITCHED_OFF, now)
            return None
        offers = await self._provider.offers()
        offer = next((one for one in offers if one.item_id == order["item_id"]), None)
        if offer is None or server_cost(offer, limits["tax"]) > order["needed"]:
            # Otherwise the same old price would begin the next order.
            await self._hosting.save_prices(offers)
            await self._orders.give_up(order, "ended", DEARER, now)
            return None
        known = [str(one.id) for one in await self._provider.servers()]
        known += [one.id for one in await self._provider.subscriptions()]
        most = self._places_on(offer.memory_mb, limits)
        await self._orders.has_script(order)
        try:
            script = await self._provider.add_script(
                order["hostname"], self._script(order["_id"], most)
            )
        except ProviderRefused as problem:
            await self._refused(order, problem, now)
            return None
        purchase = _purchase(order, script)
        # From here on, it may have been sent. Whoever finds it like this never sends it again.
        if not await self._orders.sending(order, known, now):
            return None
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
        else:
            subscription = done.subscription_id
            if done.state == "paying":
                await self._pays(order, subscription, now)
            elif done.machine:
                machine = replace(
                    done.machine, subscription_id=subscription or done.machine.subscription_id
                )
                await self._own(order, machine, done.total, now)
        return None

    async def _refused(self, order: Record, problem: ProviderRefused, now: datetime) -> None:
        reason = {"order": str(order["_id"]), "reason": str(problem)}
        logger.error("an order was refused", extra=reason)
        await self._orders.give_up(order, "refused", REFUSED, now, REST)
        await self._tidy()

    async def _pays(self, order: Record, subscription_id: str | None, now: datetime) -> None:
        known = {"subscription_id": subscription_id} if subscription_id else {}
        await self._orders.move(order, "paying", now, **known)

    async def _look(self, order: Record, now: datetime) -> timedelta | None:
        """Perhaps we have paid. So the server is looked for, and nothing is ever sent again."""
        try:
            machine = await self._ours(order)
        except ProviderRefused:
            if "provider_id" not in order:
                raise
            await self._orders.not_there(order, NO_SUCH)
            return None
        if machine:
            await self._own(order, machine, None, now)
            return None
        state, since = order["state"], now - order["sent_at"]
        if "subscription_id" not in order:
            known = set(order["known"])
            new = [one.id for one in await self._provider.subscriptions() if one.id not in known]
            if len(new) == 1:
                await self._pays(order, new[0], now)
                return None
        if state == "sending" and since > LOOKED_FOR:
            await self._orders.move(order, "unclear", now, why=NOT_KNOWN)
        elif state == "paying" and since > PAYING:
            await self._orders.move(order, "unclear", now, why=NOT_PAID)
        return timedelta(seconds=MUCH_LATER if state == "unclear" else AGAIN)

    async def _ours(self, order: Record) -> Machine | None:
        """By the number that the operator has named, by its name, or by its subscription.

        Any other new server is not ours. The operator may have bought it for something else.
        """
        if number := order.get("provider_id"):
            return await self._provider.server(number)
        found = await self._provider.servers()
        named = [one for one in found if one.hostname == order["hostname"]]
        if named:
            return named[0]
        # One that was only paid has no name of ours yet.
        paid = [one for one in found if one.state == "initial" and one.subscription_id]
        ours = order.get("subscription_id")
        return next((one for one in paid if one.subscription_id == ours), None)

    async def _own(self, order: Record, machine: Machine, total: int | None, now: datetime) -> None:
        """Saved at once, and before anything else is asked: we have paid."""
        limits, saved = await self._hosting.limits(), await self._hosting.offers(now)
        offers: list[Offer] = saved["offers"] if saved else []
        months = next((one.months for one in offers if one.item_id == order["item_id"]), 1)
        full = with_tax(order["price"], limits.get("tax") or 0)
        server: Record = {
            "_id": order["_id"],  # so the secret in its script was known before
            "state": "setting_up",
            "name": order["hostname"],
            "provider_id": machine.id,
            "memory_mb": machine.memory_mb,
            "disk_mb": machine.disk_mb,
            "cpus": machine.cpus,
            "most": places_of(machine.memory_mb, limits.get("most_places") or MOST_PLACES),
            "used": 0,
            "monthly": full // months,
            "created_at": now,
        }
        if machine.subscription_id:
            server["subscription_id"] = machine.subscription_id
        if machine.address:
            server["address"] = f"{machine.address}:{PORT}"
        why = None if total else GUESS
        await self._orders.bought(order, total or full, server, now, why)
        logger.info("a server was bought", extra={"order": str(order["_id"])})

    async def _protect(self, order: Record, now: datetime) -> timedelta | None:
        """Set up, only renewed by us, and only open to the main server. Safe to repeat."""
        if now - order["updated_at"] > SETTING_UP:
            await self._ask_operator(order, SILENT, now)
            return None
        machine = await self._provider.server(order["provider_id"])
        if machine.state == "initial":
            return await self._set_up(order, machine, now)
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
        return None

    async def _set_up(self, order: Record, machine: Machine, now: datetime) -> timedelta | None:
        """A server that was only paid. Its script is the same as when it was ordered."""
        limits = await self._hosting.limits()
        most = places_of(machine.memory_mb, limits.get("most_places") or MOST_PLACES)
        await self._orders.has_script(order)
        await self._provider.drop_script(order["hostname"])
        script = await self._provider.add_script(
            order["hostname"], self._script(order["_id"], most)
        )
        try:
            await self._provider.set_up(machine.id, _purchase(order, script))
        except ProviderRefused as problem:
            reason = {"order": str(order["_id"]), "reason": str(problem)}
            logger.error("a new server cannot be set up", extra=reason)
            await self._failed(order, now)
        return timedelta(seconds=AGAIN)

    async def _follow(self, order: Record, now: datetime) -> timedelta | None:
        """The test of a new server decides, and not the order."""
        server = await self._servers.one(order["_id"]) or {"state": "gone"}
        state, asked = server["state"], order["state"] == "needs_owner"
        if state in ("ready", "draining"):
            await self._orders.move(order, "done", now)
            await self._tidy()
            logger.info("a new server can be used", extra={"order": str(order["_id"])})
        elif asked:
            return None
        elif state == "broken" and server.get("trouble") == "size":
            await self._ask_operator(order, TOO_SMALL, now)
        elif state == "broken":
            if await self._failed(order, now):
                await self._servers.test_again(order["_id"])
        elif now - order["updated_at"] > SETTING_UP:
            await self._ask_operator(order, SILENT, now)
        elif state == "testing" and order["state"] != "testing":
            await self._orders.move(order, "testing", now)
        return None

    async def _failed(self, order: Record, now: datetime) -> bool:
        """True if it may be tried once more, on the same server (FR-915)."""
        if await self._orders.setup_failed(order["_id"]) < MOST_SETUPS:
            return True
        await self._ask_operator(order, NOT_SET_UP, now)
        return False

    async def _ask_operator(self, order: Record, why: str, now: datetime) -> None:
        logger.error("an order needs the operator", extra={"order": str(order["_id"])})
        await self._orders.move(order, "needs_owner", now, why=why)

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


def _purchase(order: Record, script_id: int) -> Purchase:
    return Purchase(
        item_id=order["item_id"],
        template_id=order["template_id"],
        data_center_id=order["data_center_id"],
        hostname=order["hostname"],
        script_id=script_id,
    )


def may_buy(provider: HostingProvider) -> bool:
    """Only the pretended provider, until the rest is built and tried.

    Renewals are missing (T859), and the first real purchase is made together with the operator
    (T871).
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
