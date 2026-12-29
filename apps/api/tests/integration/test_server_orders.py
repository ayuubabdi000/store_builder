"""A server is bought, from the need to the first store on it (010, FR-911, FR-914, FR-916, FR-930).

The provider is the pretended one, and the new server is a fake behind its door.
"""

import asyncio
import os
import random
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr

from store_builder.core.config import Settings
from store_builder.core.database import (
    Database,
    HostingData,
    NoRoom,
    OrderData,
    PlaceData,
    ServerData,
    connect,
)
from store_builder.hosting import orders as orders_program
from store_builder.hosting.adding import Adder
from store_builder.hosting.base import Done, Machine, Offer, Purchase, Subscription
from store_builder.hosting.hostinger import Hostinger
from store_builder.hosting.offers import save_offers
from store_builder.hosting.orders import Buyer, keep_buying, may_buy
from store_builder.hosting.pretend import MONTH, Pretend
from store_builder.hosting.watching import Watcher
from store_builder.sandbox.door import secret_of
from tests.conftest import ADMIN_URI
from tests.integration.test_adding_servers import Server
from tests.integration.test_watching import WELL

NOW = datetime.now(UTC).replace(microsecond=0)
MINUTE = timedelta(minutes=1)
ROOT, MAIN = "an-invented-root-secret-" + "a" * 20, "203.0.113.7"
NEED = 5_667  # three times 17.99 with 5 percent, rounded up
CHARGED = 1_088  # what the pretended provider takes for the first month
ALLOWED = {"item_id": MONTH, "data_center_id": 19, "template_id": 1130}
LIMITS: dict[str, Any] = {
    "share": 50, "tax": 5, "highest_price": 2_500, "highest_month": 50_000, "most_places": 6,
    "allowed": [ALLOWED],
}  # fmt: skip


async def files() -> Mapping[str, bytes]:
    return {"package.json": b"{}"}


class World:
    """The parts of the worker that belong together. One `round` is a minute."""

    def __init__(self, db: Database, provider: Pretend | None = None) -> None:
        self.db, self.now = db, NOW
        self.provider = provider or Pretend()
        self.there = Server()  # behind the door of every new server
        self.hosting, self.orders = HostingData(db), OrderData(db)
        self.places, self.servers = PlaceData(db), ServerData(db)
        base = Settings(_env_file=None, mongodb_uri=SecretStr("mongodb://127.0.0.1/"))
        self.settings = base.model_copy(
            update={
                "hosting_provider": "pretend",
                "hosting_secret": SecretStr(ROOT),
                "hosting_address": MAIN,
                "hosting_version": "0a1b2c3",
            }
        )
        self.buyer = Buyer(
            self.orders, self.servers, self.places, self.hosting, self.provider, self.settings
        )

        def way(server: Any) -> Any:
            return None if server["_id"] == "main" else self.there

        self.adder = Adder(self.servers, way, files)
        self.watcher = Watcher(self.servers, self.places, way, most=0, since=NOW)

    async def begin(self, *, money: int = NEED, waiting: int = 1, **limits: Any) -> list[UUID]:
        """No room on the main server, and owners who have paid and wait."""
        await self.places.begin(0, self.now)
        await self.hosting.set_limits({**LIMITS, **limits}, self.now)
        assert await self.hosting.switch(True, self.now) == []
        await save_offers(self.provider, self.hosting, self.now)
        if money:
            await self.earn(money, "in:1")
        return await self.wait_for_room(waiting)

    async def earn(self, amount: int, key: str) -> None:
        await self.hosting.change(self.now, key, lambda book: book.earn(amount, key))

    async def wait_for_room(self, count: int, *, paid: bool = True) -> list[UUID]:
        owners = [uuid4() for _ in range(count)]
        found = [{"_id": one, "at": self.now, "paid": paid} for one in owners]
        if found:
            await self.db["waiting_owners"].insert_many(found)
        return owners

    async def round(self, workers: int = 1) -> None:
        self.now += MINUTE
        await asyncio.gather(*(self.buyer.look_for_need(self.now) for _ in range(workers)))
        await asyncio.gather(*(self.buyer.go_on(self.now) for _ in range(workers)))
        await self.adder.go_on()
        await self.watcher.look(self.now)

    async def until(self, state: str, most: int = 15) -> dict[str, Any]:
        for _ in range(most):
            await self.round()
            if (order := await self.order())["state"] == state:
                return order
        raise AssertionError(f"it stays {(await self.order())['state']}")

    async def all_orders(self) -> list[dict[str, Any]]:
        return await self.db["server_orders"].find().sort("created_at", 1).to_list()

    async def order(self) -> dict[str, Any]:
        found = await self.all_orders()
        return found[-1] if found else {"state": "none"}

    async def server(self) -> dict[str, Any] | None:
        return await self.db["servers"].find_one({"_id": {"$ne": "main"}})

    async def money(self) -> tuple[int, int]:
        found = await self.hosting.money()
        return found["free"], found["reserved"]


# The whole way


async def test_from_the_need_to_the_first_store(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    order = await world.until("done")
    # The server is there, tested, and can be used at once.
    server = await world.server()
    assert server and (server["state"], server["used"], server["most"]) == ("ready", 0, 6)
    assert await world.places.keep(uuid4(), world.now) == server["_id"]
    # What was agreed, and what the provider said.
    [machine] = await world.provider.servers()
    [subscription] = await world.provider.subscriptions()
    assert server["address"] == f"{machine.address}:8443"
    assert (server["provider_id"], server["subscription_id"]) == (machine.id, subscription.id)
    assert (server["memory_mb"], server["monthly"]) == (8_192, 1_889)
    assert server["paid_until"] == subscription.ends.replace(  # type: ignore[union-attr]
        microsecond=subscription.ends.microsecond // 1_000 * 1_000  # type: ignore[union-attr]
    )
    assert (order["total"], order["price"], order["needed"]) == (CHARGED, 1_799, NEED)
    assert (order["provider_id"], order["subscription_id"]) == (machine.id, subscription.id)
    assert "open" not in order and order["tries"] == 1
    # Everything around it is done.
    assert not subscription.renews_itself  # only we renew, and only with money that is there
    assert world.provider.closed == {machine.id: MAIN}
    assert world.provider.scripts == {}  # it holds a secret, so it does not stay there
    # And then nothing more happens.
    for _ in range(5):
        await world.round()
    assert world.provider.charged == [CHARGED] and len(await world.all_orders()) == 1


async def test_the_book_says_what_happened(app_db: Database) -> None:
    world = World(app_db)
    await world.begin(money=NEED + 7)
    order = await world.until("done")
    # What was not taken stays reserved for the next two months of this server.
    assert await world.money() == (7, NEED - CHARGED) and order["held"] == NEED - CHARGED
    entries = await app_db["server_money"].find().sort("turn", 1).to_list()
    assert [(one["what"], one["amount"]) for one in entries] == [
        ("in", NEED + 7), ("reserved", NEED), ("spent", CHARGED),
    ]  # fmt: skip
    server = await world.server()
    assert server and (entries[2]["order_id"], entries[2]["server_id"]) == (
        order["_id"], server["_id"],
    )  # fmt: skip


async def test_it_is_written_down_before_it_is_sent(app_db: Database) -> None:
    """Whatever happens afterwards, we know what we have asked for (FR-912)."""
    seen: list[dict[str, Any]] = []

    class Looking(Pretend):
        async def buy(self, wanted: Purchase) -> Done:
            [order] = await app_db["server_orders"].find().to_list()
            seen.append({**order, "wanted": wanted, "text": self.scripts[wanted.script_id][1]})
            return await super().buy(wanted)

    provider = Looking()
    # Somebody has a server there already, such as the main one.
    script = await provider.add_script("other", "x")
    await Pretend.buy(provider, Purchase(MONTH, 1130, 19, "other", script))
    [old] = await provider.servers()
    world = World(app_db, provider)
    await world.begin()
    order = await world.until("done")
    [then] = seen
    assert (then["state"], then["held"], then["tries"]) == ("sending", NEED, 1)
    assert then["sent_at"] == world.now or then["sent_at"] < world.now
    assert {str(old.id), old.subscription_id} <= set(then["known"])  # to tell the new one apart
    wanted = then["wanted"]
    assert (wanted.item_id, wanted.data_center_id, wanted.template_id) == (MONTH, 19, 1130)
    assert wanted.hostname == order["hostname"] == then["hostname"]
    # The script has the secret of exactly this server, and nothing that opens another one.
    server = await world.server()
    assert server and f"RUNNER_SECRET={secret_of(ROOT, str(server['_id']))}\n" in then["text"]
    assert ROOT not in then["text"] and "MOST_SHOPS=6\n" in then["text"]
    assert f"from {MAIN} to any port 8443" in then["text"] and ":0a1b2c3" in then["text"]


async def test_no_secret_is_saved(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    await world.until("done")
    server = await world.server()
    assert server
    saved = [await app_db[name].find().to_list() for name in ("server_orders", "servers")]
    for secret in (ROOT, secret_of(ROOT, str(server["_id"])), "#!/bin/bash"):
        assert secret not in repr(saved)


async def test_no_store_goes_there_before_its_test(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    world.there.says = None  # its script still runs
    order = await world.until("setting_up")
    for _ in range(3):
        await world.round()
        with pytest.raises(NoRoom):
            await world.places.keep(uuid4(), world.now)
    assert (await world.order())["_id"] == order["_id"] and len(world.there.files) == 0
    server = await world.server()
    assert server and server["state"] == "setting_up"
    assert world.provider.scripts  # it is still needed
    world.there = Server()
    await world.until("done")
    assert len(world.there.files) == 1 and world.provider.scripts == {}


# When a server is needed


async def nothing_is_bought(world: World, rounds: int = 3) -> None:
    for _ in range(rounds):
        await world.round()
    assert await world.all_orders() == [] and world.provider.charged == []
    assert (await world.money())[1] == 0


async def test_nobody_waits(app_db: Database) -> None:
    world = World(app_db)
    await world.begin(waiting=0)
    await nothing_is_bought(world)


async def test_somebody_waits_who_has_not_paid(app_db: Database) -> None:
    world = World(app_db)
    await world.begin(waiting=0)
    await world.wait_for_room(5, paid=False)
    await nothing_is_bought(world)


async def test_there_is_room(app_db: Database) -> None:
    """A free place comes before a new server, whatever money is there."""
    world = World(app_db)
    await world.begin(waiting=2, money=10 * NEED)
    world.watcher = Watcher(world.servers, world.places, lambda _: None, most=2, since=NOW)
    await world.places.begin(2, world.now)
    await nothing_is_bought(world)
    await world.wait_for_room(1)  # one more than there are places
    await world.buyer.look_for_need(world.now)
    assert (await world.order())["state"] == "reserved"


async def test_too_little_money(app_db: Database) -> None:
    world = World(app_db)
    await world.begin(money=NEED - 1)
    await nothing_is_bought(world)
    await world.earn(1, "in:2")  # as soon as it is there, it goes on by itself
    await world.until("done")
    assert await world.money() == (0, NEED - CHARGED)


async def test_prices_that_are_too_old(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    await app_db["hosting_offers"].update_one({}, {"$set": {"at": NOW - timedelta(hours=25)}})
    await nothing_is_bought(world)


async def test_the_best_of_what_is_allowed(app_db: Database) -> None:
    """The lowest price for one place, and nothing that is not on the operator's list."""

    class Shop(Pretend):
        async def offers(self) -> list[Offer]:
            [small, *_] = await super().offers()
            return [
                replace(small, item_id="small", price=1_799, memory_mb=8_192),  # 6 places
                replace(small, item_id="large", price=3_000, memory_mb=16_384),  # 14 places
                replace(small, item_id="cheap", price=100, memory_mb=65_536),  # not allowed
                replace(small, item_id="tiny", price=1, memory_mb=2_048),  # no place
                replace(small, item_id="unknown", price=1, memory_mb=None),
            ]

    names = ("small", "large", "tiny", "unknown", "gone")
    world = World(app_db, Shop())
    await world.begin(
        money=100_000,
        allowed=[{**ALLOWED, "item_id": name} for name in names],
        most_places=50,
        highest_price=10_000,
    )
    await world.buyer.look_for_need(world.now)
    assert (await world.order())["item_id"] == "large"


# Many at the same moment


async def test_ten_owners_at_the_same_moment(app_db: Database) -> None:
    """Their payments arrive together, and each one looks for a server. One is bought."""
    world = World(app_db)
    await world.begin(money=0, waiting=0)

    async def one_owner(number: int) -> None:
        await world.earn(NEED // 10 + 1, f"in:{number}")
        await world.wait_for_room(1)
        await world.buyer.look_for_need(world.now)

    await asyncio.gather(*(one_owner(number) for number in range(10)))
    await world.until("done")
    assert world.provider.charged == [CHARGED] and len(await world.provider.servers()) == 1
    server = await world.server()
    assert server

    async def go_online() -> Any:
        try:
            return await world.places.keep(uuid4(), world.now)
        except NoRoom:
            return None

    got = await asyncio.gather(*(go_online() for _ in range(10)))
    assert got.count(server["_id"]) == 6 and got.count(None) == 4
    # Four still wait. The money of the first server is not used a second time.
    await app_db["waiting_owners"].delete_many({})
    await world.wait_for_room(4)
    for _ in range(5):
        await world.round()
    assert world.provider.charged == [CHARGED] and len(await world.all_orders()) == 1


async def test_a_second_server_only_after_the_first(app_db: Database) -> None:
    world = World(app_db)
    await world.begin(money=2 * NEED, waiting=10)
    first = await world.until("done")
    assert len(await world.all_orders()) == 1  # ten wait, and six will find a place
    second = await world.until("done")
    if second["_id"] == first["_id"]:
        await world.round()
        second = await world.until("done")
    assert second["_id"] != first["_id"] and world.provider.charged == [CHARGED] * 2
    assert await world.money() == (0, 2 * (NEED - CHARGED))
    for _ in range(5):  # twelve places for ten owners
        await world.round()
    assert len(await world.all_orders()) == 2


async def test_two_workers_at_the_same_time(app_db: Database) -> None:
    """While a new version starts, the old worker still runs. Neither buys what the other does."""
    world = World(app_db)
    await world.begin(money=5 * NEED)
    for _ in range(12):
        await world.round(workers=5)
    order = await world.order()
    assert (order["state"], order["tries"]) == ("done", 1)
    assert world.provider.charged == [CHARGED] and len(await world.provider.servers()) == 1
    assert await world.money() == (4 * NEED, NEED - CHARGED)
    assert await app_db["servers"].count_documents({"_id": {"$ne": "main"}}) == 1


# What must not go wrong with real money


async def test_a_purchase_is_saved_before_anything_else_is_asked(app_db: Database) -> None:
    """Every question after the purchase fails, and still we know that we have paid."""

    class Away(Pretend):
        async def buy(self, wanted: Purchase) -> Done:
            done = await super().buy(wanted)
            for what in ("servers", "server", "subscriptions", "stop_renewing", "close_doors"):
                self.mistakes[what] = ["never_arrived"] * 3
            return done

    world = World(app_db, Away())
    await world.begin()
    await world.round()
    order = await world.order()
    assert (order["state"], order["total"]) == ("bought", CHARGED) and await world.server()
    assert await world.money() == (0, NEED - CHARGED)
    await world.until("done", most=40)
    assert world.provider.charged == [CHARGED]


async def test_a_new_server_without_an_address_yet(app_db: Database) -> None:
    class Slow(Pretend):
        async def buy(self, wanted: Purchase) -> Done:
            done = await super().buy(wanted)
            assert done.machine
            return replace(done, machine=replace(done.machine, address=None))

    world = World(app_db, Slow())
    await world.begin()
    await world.round()
    server = await world.server()
    assert server and "address" not in server
    await world.until("done")
    server = await world.server()
    assert server and server["address"].startswith("203.0.113.")


async def test_places_that_are_free_again_count(app_db: Database) -> None:
    """A store that was closed, and one that did not start, still have a place in the list."""
    world = World(app_db)
    await world.begin(waiting=2)
    await world.places.begin(2, world.now)
    ended = {"_id": uuid4(), "server_id": "main", "state": "kept", "at": NOW}
    await app_db["places"].insert_many(
        [
            {"_id": uuid4(), "server_id": "main", "state": "used", "at": NOW},
            {**ended, "kept_until": NOW - MINUTE},
        ]
    )
    await app_db["servers"].update_one({"_id": "main"}, {"$set": {"used": 2}})
    await nothing_is_bought(world)


@pytest.mark.parametrize("name", ["hosting_secret", "hosting_address", "hosting_version"])
async def test_without_a_setting_no_money_is_reserved(app_db: Database, name: str) -> None:
    """Otherwise a server would be bought that nobody can set up."""
    world = World(app_db)
    await world.begin()
    empty: Any = SecretStr("") if name == "hosting_secret" else ""
    world.buyer = Buyer(
        world.orders, world.servers, world.places, world.hosting, world.provider,
        world.settings.model_copy(update={name: empty}),
    )  # fmt: skip
    await nothing_is_bought(world)


async def test_a_price_that_rose_is_not_paid(app_db: Database) -> None:
    """The saved price is up to an hour old. The one that counts is asked for just before."""
    world = World(app_db)
    await world.begin(money=NEED + 1_000)
    world.provider.price += 1
    await world.round()
    order = await world.order()
    assert order["state"] == "ended" and await world.money() == (NEED + 1_000, 0)
    assert world.provider.charged == []
    # The new price is known now. So the next order is for it, and not for the old one again.
    order = await world.until("done")
    assert (order["price"], len(await world.all_orders())) == (1_800, 2)


# Something breaks (T852). Each time: how many servers are there, and what does the book say?


async def one_server(world: World, order: dict[str, Any]) -> None:
    """Bought once, charged once, and nothing of the money is lost or used twice."""
    assert order["state"] == "done" and len(await world.all_orders()) == 1
    assert world.provider.charged == [CHARGED] and len(await world.provider.servers()) == 1
    assert await world.db["servers"].count_documents({"_id": {"$ne": "main"}}) == 1
    free, reserved = await world.money()
    spent = await world.db["server_money"].find({"what": "spent"}).to_list()
    assert len(spent) == 1 and free + reserved + spent[0]["amount"] == NEED
    for _ in range(4):  # if the provider was away in that moment, the script goes a little later
        await world.round()
    assert reserved == order["held"] and world.provider.scripts == {}


async def test_a_lost_answer_is_looked_up(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["answer_lost"]
    order = await world.until("done")
    await one_server(world, order)
    # Nobody told us the bill. So the higher price counts, and the book says that it is a guess.
    [spent] = await app_db["server_money"].find({"what": "spent"}).to_list()
    assert spent["amount"] == order["total"] == 1_889 and "not told" in spent["why"]


async def test_an_order_that_never_arrived(app_db: Database) -> None:
    """After half an hour the operator decides. The program never sends it again (R3)."""
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["never_arrived"]
    for _ in range(29):
        await world.round()
    assert (await world.order())["state"] == "sending"
    order = await world.until("unclear", most=5)
    assert order["why"].endswith(".") and await world.money() == (0, NEED)
    for _ in range(30):
        await world.round()
    assert world.provider.charged == [] and len(await world.all_orders()) == 1


async def test_a_server_that_appears_late(app_db: Database) -> None:
    """It is still looked for while the operator has not decided."""

    class Late(Pretend):
        hidden = True

        async def servers(self) -> list[Machine]:
            return [] if self.hidden else await super().servers()

        async def subscriptions(self) -> list[Subscription]:
            return [] if self.hidden else await super().subscriptions()

    provider = Late()
    world = World(app_db, provider)
    await world.begin()
    provider.mistakes["buy"] = ["answer_lost"]
    await world.until("unclear", most=40)
    provider.hidden = False
    await one_server(world, await world.until("done", most=30))


async def test_a_payment_that_takes_its_time(app_db: Database) -> None:
    """202: paid later, and not set up. Then we set up that same server (R4)."""
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["paying"]
    await world.until("paying", most=1)
    for _ in range(5):
        await world.round()
    assert (await world.order())["state"] == "paying" and world.provider.charged == []
    world.provider.paid()
    order = await world.until("done")
    await one_server(world, order)
    [machine] = await world.provider.servers()
    assert machine.hostname == order["hostname"]


async def test_a_payment_that_never_arrives(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["payment_failed"]
    await world.until("paying", most=1)
    world.now += timedelta(hours=23)
    await world.round()
    assert (await world.order())["state"] == "paying"
    world.now += timedelta(hours=1)
    await world.until("unclear", most=2)
    assert world.provider.charged == [] and await world.money() == (0, NEED)


async def test_a_server_of_the_operator_is_never_taken(app_db: Database) -> None:
    """While we look, they buy one for something else."""
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["never_arrived"]
    await world.round()
    script = await world.provider.add_script("private", "x")
    await Pretend.buy(world.provider, Purchase(MONTH, 1130, 19, "private", script))
    for _ in range(40):
        await world.round()
    assert await world.server() is None and (await world.order())["state"] in ("unclear", "paying")


async def test_a_refusal(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["refused"]
    await world.round()
    order = await world.order()
    assert order["state"] == "refused" and "open" not in order and "held" not in order
    assert await world.money() == (NEED, 0) and world.provider.scripts == {}


async def test_a_refused_need_is_not_asked_every_minute(app_db: Database) -> None:
    """Otherwise the operator finds hundreds of refused orders, and the provider is angry."""
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["refused"] * 50
    for _ in range(50):
        await world.round()
    assert len(await world.all_orders()) == 1
    world.now += timedelta(hours=1)
    await save_offers(world.provider, world.hosting, world.now)
    await world.round()
    assert len(await world.all_orders()) == 2


async def test_a_worker_that_stops_anywhere(app_db: Database) -> None:
    """After every single question to the provider, and before it. Then another one goes on."""
    asked = [
        "offers", "servers", "subscriptions", "add_script", "buy", "server", "stop_renewing",
        "close_doors", "drop_script",
    ]  # fmt: skip
    for name in asked:
        for after in (False, True):
            world = World(app_db)
            await clean(app_db)
            await world.begin()
            stop_once(world.provider, name, after=after)
            stopped = 0
            for _ in range(40):
                try:
                    await world.round()
                except asyncio.CancelledError:
                    stopped += 1
                    world.now += timedelta(minutes=11)  # until another worker takes it up
                    await save_offers(world.provider, world.hosting, world.now)
                if (await world.order())["state"] in ("done", "unclear"):
                    break
            assert stopped == 1, name
            order = await world.order()
            if (name, after) == ("buy", False):
                # Nobody can know that it was not sent. The operator says so.
                assert order["state"] == "unclear" and world.provider.charged == []
            else:
                await one_server(world, order)


async def clean(db: Database) -> None:
    """Only for this file. The book itself can never be emptied by the program."""
    client = connect(ADMIN_URI)
    for name in ("servers", "places", "server_looks", "server_orders", "server_money",
                 "hosting_money", "hosting_limits", "hosting_offers",
                 "waiting_owners"):  # fmt: skip
        await client[db.name][name].delete_many({})
    await client.close()


def stop_once(provider: Pretend, name: str, *, after: bool) -> None:
    real, done = getattr(provider, name), False

    async def stopping(*values: Any) -> Any:
        nonlocal done
        if not done and not after:
            done = True
            raise asyncio.CancelledError
        found = await real(*values)
        if not done:
            done = True
            raise asyncio.CancelledError
        return found

    setattr(provider, name, stopping)


async def test_many_random_orders(app_db: Database) -> None:
    """Whatever goes wrong, in whatever order: never two servers for one order (SC-901)."""
    rare = random.Random(int(os.environ.get("RANDOM_SEED") or 20261229))  # noqa: S311
    kinds: list[Any] = ["answer_lost", "never_arrived", "busy"]
    for _ in range(int(os.environ.get("RANDOM_ORDERS") or 12)):  # more of them by hand
        await clean(app_db)
        world = World(app_db)
        await world.begin()
        for what in ("offers", "servers", "server", "subscriptions", "add_script", "set_up",
                     "stop_renewing", "close_doors", "drop_script"):  # fmt: skip
            world.provider.mistakes[what] = rare.choices(kinds, k=rare.randrange(3))
        first: list[Any] = rare.choices([*kinds, "paying", "payment_failed"], k=rare.randrange(3))
        world.provider.mistakes["buy"] = first
        for number in range(60):
            await world.round(workers=rare.choice((1, 1, 3)))
            if number % 7 == 6:
                world.provider.paid()
        order = await world.order()
        servers = len(await world.provider.servers())
        assert len(await world.all_orders()) == 1 and servers == len(world.provider.charged) <= 1
        if servers:
            await one_server(world, order)
        else:
            assert await world.money() == (0, NEED)  # held until the operator decides
            assert order["state"] in ("sending", "unclear", "paying")


# Setting up


async def test_a_test_that_fails_twice(app_db: Database) -> None:
    """It is repeated on the same server (FR-915)."""
    world = World(app_db)
    await world.begin()
    world.there.status = 500
    for _ in range(12):
        await world.round()
        if len(world.there.files) == 2:
            world.there.status = 200
    await one_server(world, await world.order())
    assert len(world.there.files) == 3


async def test_after_three_times_the_operator_is_asked(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    world.there.status = 500
    order = await world.until("needs_owner")
    for _ in range(10):
        await world.round()
    assert len(world.there.files) == 3 and world.provider.charged == [CHARGED]
    server = await world.server()
    assert server and server["state"] == "broken" and order["why"].endswith(".")
    # They have repaired it, and say so.
    world.there.status = 200
    assert await world.orders.again(order["_id"], world.now)
    await one_server(world, await world.until("done"))


async def test_a_new_server_that_stays_silent(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    world.there.says = None
    await world.until("setting_up")
    for _ in range(55):
        await world.round()
    assert (await world.order())["state"] == "setting_up"
    await world.until("needs_owner")
    world.there.says = WELL  # it was only slow
    await one_server(world, await world.until("done"))


async def test_a_server_that_was_only_paid_and_refuses_to_be_set_up(app_db: Database) -> None:
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["paying"]
    await world.until("paying", most=1)
    world.provider.paid()
    world.provider.mistakes["set_up"] = ["refused"] * 3
    await world.until("needs_owner", most=60)
    assert world.provider.charged == [CHARGED] and len(await world.provider.servers()) == 1


async def test_too_many_requests(app_db: Database) -> None:
    """The one answer after which the same order may be sent again. But not at once."""
    world = World(app_db)
    await world.begin()
    world.provider.mistakes["buy"] = ["busy"]
    await world.round()
    assert (await world.order())["state"] == "reserved" and world.provider.charged == []
    order = await world.until("done")
    assert order["tries"] == 2 and world.provider.charged == [CHARGED]


# The operator's word


async def test_switched_off_before_it_is_sent(app_db: Database) -> None:
    """FR-930. Nothing is sent, and the money is free again at once."""
    world = World(app_db)
    await world.begin()
    await world.buyer.look_for_need(world.now)
    assert await world.money() == (0, NEED)
    await world.hosting.switch(False, world.now)
    for _ in range(3):
        await world.round()
    assert world.provider.charged == [] and await world.money() == (NEED, 0)
    order = await world.order()
    assert order["state"] == "ended" and "open" not in order and order["why"].endswith(".")
    assert not order.get("held")
    # Switched on again, the need is still there, and a new order begins.
    await world.hosting.switch(True, world.now)
    await world.until("done")
    assert world.provider.charged == [CHARGED]


async def test_switched_off_after_it_was_bought(app_db: Database) -> None:
    """The server is paid. So it is set up, and nothing else is bought."""
    world = World(app_db)
    await world.begin(money=3 * NEED, waiting=10)
    await world.until("bought")
    await world.hosting.switch(False, world.now)
    await world.until("done")
    for _ in range(5):
        await world.round()
    assert world.provider.charged == [CHARGED] and len(await world.all_orders()) == 1


async def test_what_waits_for_a_yes_is_not_sent(app_db: Database) -> None:
    world = World(app_db)
    await world.begin(highest_price=1)
    for _ in range(5):
        await world.round()
    [order] = await world.all_orders()
    assert order["state"] == "waits" and world.provider.charged == []
    assert await world.money() == (NEED, 0) and world.provider.scripts == {}
    assert (await world.orders.approve(order["_id"], NEED, "operator", world.now)).result
    done = await world.until("done")
    assert done["_id"] == order["_id"] and done["approved_by"] == "operator"


# The loop of the worker


async def test_nothing_real_is_bought_yet() -> None:
    """The real provider is connected for reading only, until T853, T854, and T871."""
    real = Hostinger("an-invented-token")
    assert may_buy(Pretend()) and not may_buy(real)
    await real.close()
    worker = Path(orders_program.__file__).parents[1] / "jobs" / "worker.py"
    text = worker.read_text(encoding="utf-8")
    assert text.count("keep_buying(") == 1
    assert "if provider and may_buy(provider):" in text.partition("keep_buying(")[0]


async def test_it_goes_on_after_an_error() -> None:
    asked, done = [], asyncio.Event()

    class Bad:
        async def look_for_need(self, now: datetime) -> None:
            asked.append("need")
            raise RuntimeError("the database is away")

        async def go_on(self, now: datetime) -> None:
            asked.append("go on")
            if len(asked) > 3:
                done.set()

    task = asyncio.create_task(keep_buying(Bad(), pause=0.01))  # type: ignore[arg-type]
    async with asyncio.timeout(5):
        await done.wait()
    task.cancel()
    assert asked[:4] == ["need", "go on"] * 2  # an open order goes on, whatever else fails
