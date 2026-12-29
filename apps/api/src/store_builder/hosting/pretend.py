"""A hosting provider that does not exist (010, NFR-904). It buys nothing, and reaches nobody.

It can make each mistake that a real one can make. Tests ask for them with `mistakes`. In a test
copy, a person chooses an offer whose name says what goes wrong. It remembers only until it stops.
"""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import count
from typing import Literal

from store_builder.core.days import add_months
from store_builder.hosting.base import (
    Done,
    Machine,
    Offer,
    ProviderAway,
    ProviderRefused,
    Purchase,
    Subscription,
    Unclear,
)

Mistake = Literal[
    "refused",  # a clear no
    "busy",  # too many requests, nothing was done
    "never_arrived",  # no answer, and nothing was done
    "answer_lost",  # no answer, but it was done
    "paying",  # the payment is on its way. `paid()` finishes it.
    "payment_failed",  # the same, but it never arrives
]
TAX = 21  # percent
ADDRESS = "203.0.113."  # reserved for examples, so nobody is there
SIZE = {"memory_mb": 8_192, "disk_mb": 102_400, "cpus": 2}
MONTH = "pretend-kvm2-1m"
NAMES: dict[str, tuple[str, Mistake | None]] = {
    MONTH: ("Pretended server", None),
    "pretend-refused-1m": ("Pretended server that is refused", "refused"),
    "pretend-lost-1m": ("Pretended server whose answer is lost", "answer_lost"),
    "pretend-nothing-1m": ("Pretended server that never arrives", "never_arrived"),
    "pretend-slow-1m": ("Pretended server whose payment never ends", "payment_failed"),
}


@dataclass
class _Paying:
    subscription_id: str
    wanted: Purchase | None  # None for a renewal


class Pretend:
    name = "pretend"

    def __init__(self) -> None:
        self.price, self.first_price = 1_799, 899
        # The next mistakes of each thing that can be asked, such as mistakes["buy"].
        self.mistakes: defaultdict[str, list[Mistake]] = defaultdict(list)
        self.charged: list[int] = []  # what a real one would have taken, in cents
        self.scripts: dict[int, tuple[str, str]] = {}
        self.closed: dict[int, str] = {}  # the only address that each server lets in
        self._machines: dict[int, Machine] = {}
        self._subscriptions: dict[str, Subscription] = {}
        self._paying: list[_Paying] = []
        self._numbers = count(1)

    async def close(self) -> None:
        pass

    def _fail(self, what: str, mistake: Mistake | None = None) -> Mistake | None:
        """Raises what happens before anything is done, and returns what happens afterwards."""
        waiting = self.mistakes[what]
        found = waiting.pop(0) if waiting else mistake
        if found == "refused":
            raise ProviderRefused("pretended no")
        if found == "busy":
            raise ProviderAway("pretended to be busy", 60)
        if found == "never_arrived":
            raise self._no_answer(what)
        return found

    @staticmethod
    def _no_answer(what: str) -> Exception:
        """As with a real one: only where money is spent does it matter what has happened."""
        reason = "pretended to be silent"
        return Unclear(reason) if what in ("buy", "renew") else ProviderAway(reason)

    async def offers(self) -> list[Offer]:
        self._fail("offers")
        return [
            Offer(item_id, name, self.price, self.first_price, 1, **SIZE)
            for item_id, (name, _) in NAMES.items()
        ]

    async def data_centers(self) -> dict[int, str]:
        self._fail("data_centers")
        return {19: "Pretended place"}

    async def templates(self) -> dict[int, str]:
        self._fail("templates")
        return {1130: "Pretended system"}

    async def servers(self) -> list[Machine]:
        self._fail("servers")
        found = list(self._machines.values())
        for one in found:  # what is being made is ready at the next look
            if one.state == "creating":
                self._machines[one.id] = replace(one, state="running")
        return found

    async def server(self, server_id: int) -> Machine:
        self._fail("server")
        for one in await self.servers():
            if one.id == server_id:
                return one
        raise ProviderRefused("there is no such server")

    async def subscriptions(self) -> list[Subscription]:
        self._fail("subscriptions")
        return list(self._subscriptions.values())

    async def buy(self, wanted: Purchase) -> Done:
        if wanted.item_id not in NAMES or wanted.script_id not in self.scripts:
            raise ProviderRefused("there is no such offer or script")
        mistake = self._fail("buy", NAMES[wanted.item_id][1])
        number = next(self._numbers)
        subscription = f"pretend-{number}"
        if mistake in ("paying", "payment_failed"):
            if mistake == "paying":
                self._paying.append(_Paying(subscription, wanted))
            return Done("paying", number, subscription)
        machine = self._make(subscription, wanted, "creating")
        total = self._charge(self.first_price)
        if mistake == "answer_lost":
            raise self._no_answer("buy")
        return Done("done", number, subscription, total, machine)

    async def renew(self, subscription_id: str) -> Done:
        if subscription_id not in self._subscriptions:
            raise ProviderRefused("there is no such subscription")
        mistake = self._fail("renew")
        number = next(self._numbers)
        if mistake in ("paying", "payment_failed"):
            if mistake == "paying":
                self._paying.append(_Paying(subscription_id, None))
            return Done("paying", number, subscription_id)
        total = self._longer(subscription_id)
        if mistake == "answer_lost":
            raise self._no_answer("renew")
        return Done("done", number, subscription_id, total)

    def paid(self) -> None:
        """The payments that were on their way have arrived. New servers are not set up."""
        waiting, self._paying = self._paying, []
        for one in waiting:
            if one.wanted is None:
                self._longer(one.subscription_id)
            else:
                self._make(one.subscription_id, one.wanted, "initial")
                self._charge(self.first_price)

    async def stop_renewing(self, subscription_id: str) -> None:
        if subscription_id not in self._subscriptions:
            raise ProviderRefused("there is no such subscription")
        mistake = self._fail("stop_renewing")
        old = self._subscriptions[subscription_id]
        self._subscriptions[subscription_id] = replace(old, renews_itself=False)
        if mistake:
            raise self._no_answer("stop_renewing")

    async def set_up(self, server_id: int, wanted: Purchase) -> Machine:
        if (await self.server(server_id)).state != "initial":
            raise ProviderRefused("only a new server can be set up")
        mistake = self._fail("set_up")
        made = replace(self._machines[server_id], state="creating", hostname=wanted.hostname)
        self._machines[server_id] = made
        if mistake:
            raise self._no_answer("set_up")
        return made

    async def add_script(self, name: str, text: str) -> int:
        mistake = self._fail("add_script")
        for number, (known, old) in self.scripts.items():
            if known == name:
                if old != text:
                    raise ProviderRefused("another script has this name")
                return number
        number = next(self._numbers)
        self.scripts[number] = (name, text)
        if mistake:
            raise self._no_answer("add_script")
        return number

    async def drop_script(self, name: str) -> None:
        mistake = self._fail("drop_script")
        self.scripts = {key: one for key, one in self.scripts.items() if one[0] != name}
        if mistake:
            raise self._no_answer("drop_script")

    async def close_doors(self, server_id: int, main: str) -> None:
        if server_id not in self._machines:
            raise ProviderRefused("there is no such server")
        mistake = self._fail("close_doors")
        self.closed[server_id] = main
        if mistake:
            raise self._no_answer("close_doors")

    def _make(self, subscription_id: str, wanted: Purchase, state: str) -> Machine:
        number = next(self._numbers)
        # One that is not set up has a name of the provider's own, as a real one has.
        name = f"pretend{number}.invalid" if state == "initial" else wanted.hostname
        address = f"{ADDRESS}{number % 250 + 1}"
        machine = Machine(
            number, subscription_id, wanted.data_center_id, name, state, address, **SIZE
        )
        self._machines[number] = machine
        end = add_months(datetime.now(UTC), 1)
        self._subscriptions[subscription_id] = Subscription(
            subscription_id, "active", True, end, self.price, "USD"
        )
        return machine

    def _longer(self, subscription_id: str) -> int:
        old = self._subscriptions[subscription_id]
        end = add_months(old.ends or datetime.now(UTC), 1)
        self._subscriptions[subscription_id] = replace(old, ends=end)
        return self._charge(self.price)

    def _charge(self, price: int) -> int:
        total = -(-price * (100 + TAX) // 100)
        self.charged.append(total)
        return total
