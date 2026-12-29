"""Servers are renewed 7 days before their end, and only with money that is there (010, FR-921,
FR-932)."""

from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from typing import Any

import pytest

from store_builder.core.database import Database, SignData
from store_builder.hosting.base import Done, Subscription
from store_builder.hosting.pretend import Pretend
from store_builder.hosting.renewing import SIGN, Renewer
from tests.integration.test_server_orders import World

NEED = 6_531  # three times 17.99 with 21 percent, as the pretended provider takes it
FIRST, LATER = 1_088, 2_177  # the first month, and each later one


class Renewing(World):
    def __init__(self, db: Database, provider: Pretend | None = None) -> None:
        super().__init__(db, provider)
        self.signs = SignData(db)
        self.renewer = Renewer(
            self.orders, self.servers, self.places, self.hosting, self.signs, self.provider
        )

    async def bought(self) -> dict[str, Any]:
        """A server with one store, that ends in a month."""
        await self.begin(money=NEED, tax=21)
        await self.until("done")
        server = await self.server()
        assert server
        await self.db["servers"].update_one({"_id": server["_id"]}, {"$set": {"used": 1}})
        store = {"_id": server["_id"], "server_id": server["_id"], "state": "kept"}
        store |= {"at": self.now, "kept_until": self.now + timedelta(days=900)}
        await self.db["places"].insert_one(store)
        return server

    async def ends(self) -> datetime:
        [paid] = await self.provider.subscriptions()
        assert paid.ends
        return paid.ends

    async def days_before(self, days: float) -> None:
        self.now = await self.ends() - timedelta(days=days)

    async def turn(self, times: int = 1) -> None:
        for _ in range(times):
            self.now += timedelta(minutes=1)
            await self.renewer.look(self.now)
            await self.renewer.go_on(self.now)

    async def renewals(self) -> list[dict[str, Any]]:
        return [one for one in await self.all_orders() if one["kind"] == "renew"]

    async def worried(self) -> bool:
        return any(name == SIGN and trouble for name, _, trouble in await self.signs.read())


@pytest.fixture
async def world(app_db: Database) -> AsyncIterator[Renewing]:
    made = Renewing(app_db)
    await made.bought()
    yield made


async def test_a_week_before_the_end(world: Renewing) -> None:
    end = await world.ends()
    await world.days_before(7.1)
    await world.turn(3)
    assert await world.renewals() == [] and not await world.worried()
    await world.days_before(6.9)
    await world.turn(3)
    [order] = await world.renewals()
    assert (order["state"], order["total"], "open" in order) == ("done", LATER, False)
    assert await world.ends() > end and world.provider.charged == [FIRST, LATER]
    server = await world.server()
    assert server and abs(server["paid_until"] - await world.ends()) < timedelta(seconds=1)
    # It was paid from what was reserved when the server was bought.
    assert await world.money() == (0, NEED - FIRST - LATER)
    await world.turn(10)
    assert len(await world.renewals()) == 1


async def test_until_the_money_is_used_up(world: Renewing) -> None:
    """Two more months were reserved. The next one needs new money, or somebody is told."""
    await world.days_before(6)
    await world.turn(3)
    assert await world.money() == (0, NEED - FIRST - LATER)
    await world.days_before(6)
    await world.turn(3)
    assert world.provider.charged == [FIRST, LATER, LATER]
    end = await world.ends()
    await world.days_before(9.5)
    await world.turn()
    assert await world.worried()  # at least 7 days before
    await world.days_before(3)
    await world.turn(5)
    assert await world.ends() == end and len(world.provider.charged) == 3
    # As soon as owners have paid, it goes on by itself.
    await world.earn(LATER, "in:later")
    await world.turn(3)
    assert await world.ends() > end and not await world.worried()


async def test_the_provider_never_renews_by_itself(world: Renewing) -> None:
    from dataclasses import replace

    [paid] = await world.provider.subscriptions()
    world.provider._subscriptions[paid.id] = replace(paid, renews_itself=True)
    await world.turn()
    [paid] = await world.provider.subscriptions()
    assert not paid.renews_itself


@pytest.mark.parametrize("mistake", ["answer_lost", "paying"])
async def test_an_answer_that_comes_later(world: Renewing, mistake: Any) -> None:
    end = await world.ends()
    await world.days_before(5)
    world.provider.mistakes["renew"] = [mistake]
    await world.turn(3)
    if mistake == "paying":
        assert (await world.renewals())[0]["state"] == "paying"
        world.provider.paid()
        await world.turn(3)
    [order] = await world.renewals()
    assert order["state"] == "done" and await world.ends() > end
    assert world.provider.charged == [FIRST, LATER]


async def test_a_renewal_that_never_arrived(world: Renewing) -> None:
    """It is never sent again by itself. The operator says that nothing was paid."""
    await world.days_before(5)
    world.provider.mistakes["renew"] = ["never_arrived"]
    await world.turn(40)
    [order] = await world.renewals()
    assert order["state"] == "unclear" and world.provider.charged == [FIRST]
    assert await world.worried()
    assert await world.orders.give_up(order, "ended", "You said so.", world.now)
    await world.turn(3)
    assert world.provider.charged == [FIRST, LATER]


async def test_a_refusal(world: Renewing) -> None:
    await world.days_before(5)
    world.provider.mistakes["renew"] = ["refused"]
    free, reserved = await world.money()
    await world.turn(30)
    [order] = await world.renewals()
    assert order["state"] == "refused" and await world.worried()
    assert sum(await world.money()) == free + reserved
    world.now += timedelta(hours=6)
    await world.turn(3)
    assert world.provider.charged == [FIRST, LATER]


async def test_a_stuck_purchase_beside_it(world: Renewing) -> None:
    """FR-932: a server that runs must not end because of it."""
    await world.earn(NEED, "in:2")
    await world.wait_for_room(20)
    world.provider.mistakes["buy"] = ["never_arrived"]
    await world.buyer.look_for_need(world.now)
    await world.buyer.go_on(world.now)
    [stuck] = [one for one in await world.all_orders() if one["state"] == "sending"]
    await world.days_before(5)
    await world.turn(3)
    [order] = await world.renewals()
    assert order["state"] == "done" and stuck["kind"] == "buy"


async def test_two_workers(world: Renewing) -> None:
    import asyncio

    await world.days_before(5)
    for _ in range(4):
        await asyncio.gather(*(world.turn() for _ in range(4)))
    assert world.provider.charged == [FIRST, LATER]


async def test_switched_off(world: Renewing) -> None:
    await world.hosting.switch(False, world.now)
    await world.days_before(5)
    await world.turn(5)
    assert world.provider.charged == [FIRST] and await world.worried()
    await world.hosting.switch(True, world.now)
    await world.turn(3)
    assert world.provider.charged == [FIRST, LATER]


async def test_above_a_limit_it_waits_for_a_yes(world: Renewing) -> None:
    from tests.integration.test_server_orders import LIMITS

    await world.hosting.set_limits({**LIMITS, "tax": 21, "highest_month": 1}, world.now)
    await world.days_before(5)
    await world.turn(5)
    [order] = await world.renewals()
    assert order["state"] == "waits" and "month" in order["why"] and await world.worried()
    done = await world.orders.approve(order["_id"], LATER, "operator", world.now)
    assert done.result == "reserved"
    await world.turn(3)
    assert world.provider.charged == [FIRST, LATER]


async def test_the_operator_renewed_it_there(world: Renewing) -> None:
    """In their account. Then we learn the new end, and pay nothing."""
    await world.days_before(5)
    [paid] = await world.provider.subscriptions()
    await Pretend.renew(world.provider, paid.id)
    await world.turn(3)
    assert await world.renewals() == [] and world.provider.charged == [FIRST, LATER]


async def test_an_empty_server_is_left_to_end(world: Renewing) -> None:
    await world.db["places"].delete_many({})
    await world.db["servers"].update_many({"_id": {"$ne": "main"}}, {"$set": {"used": 0}})
    await world.db["waiting_owners"].delete_many({})
    await world.days_before(5)
    await world.turn(5)
    assert world.provider.charged == [FIRST] and not await world.worried()
    await world.days_before(-1)
    await world.turn()
    server = await world.server()
    assert server and server["state"] == "ended"


async def test_a_worker_that_stops_while_renewing(app_db: Database) -> None:
    import asyncio

    class Stops(Pretend):
        once = True

        async def renew(self, subscription_id: str) -> Done:
            done = await super().renew(subscription_id)
            if self.once:
                self.once = False
                raise asyncio.CancelledError
            return done

        async def subscriptions(self) -> list[Subscription]:
            return await super().subscriptions()

    world = Renewing(app_db, Stops())
    await world.bought()
    await world.days_before(5)
    with pytest.raises(asyncio.CancelledError):
        await world.turn(3)
    world.now += timedelta(minutes=11)
    await world.turn(3)
    [order] = await world.renewals()
    assert order["state"] == "done" and world.provider.charged == [FIRST, LATER]


async def about_to_send(world: Renewing) -> dict[str, Any]:
    """The money is reserved, and nothing was sent yet."""
    await world.days_before(5)
    await world.renewer.look(world.now)
    [order] = await world.renewals()
    assert order["state"] == "reserved"
    return order


async def test_the_price_rises_just_before_it_is_sent(world: Renewing) -> None:
    from dataclasses import replace

    await about_to_send(world)
    total = sum(await world.money())
    [paid] = await world.provider.subscriptions()
    world.provider._subscriptions[paid.id] = replace(paid, renewal_price=paid.renewal_price + 1)
    await world.renewer.go_on(world.now)
    [order] = await world.renewals()
    assert order["state"] == "ended" and world.provider.charged == [FIRST]
    assert sum(await world.money()) == total  # all of it is free again


async def test_switched_off_just_before_it_is_sent(world: Renewing) -> None:
    await about_to_send(world)
    await world.hosting.switch(False, world.now)
    await world.renewer.go_on(world.now)
    [order] = await world.renewals()
    assert order["state"] == "ended" and world.provider.charged == [FIRST]


async def test_nothing_is_paid_for_a_server_that_is_gone(world: Renewing) -> None:
    await world.db["servers"].update_many({"_id": {"$ne": "main"}}, {"$set": {"state": "lost"}})
    await world.days_before(5)
    await world.turn(3)
    assert world.provider.charged == [FIRST] and await world.worried()
    await world.db["servers"].update_many({"_id": {"$ne": "main"}}, {"$set": {"state": "ready"}})
    await world.turn(3)
    assert world.provider.charged == [FIRST, LATER] and not await world.worried()


async def test_money_of_the_operator_needs_their_yes(world: Renewing) -> None:
    for _ in range(2):  # what customers have paid is used up
        await world.days_before(6)
        await world.turn(3)
    await world.hosting.change(
        world.now, "hand:1", lambda book: book.earn(LATER, "hand:1", by_hand=True)
    )
    await world.days_before(6)
    await world.turn(5)
    order = next(one for one in await world.renewals() if one["state"] != "done")
    assert order["state"] == "waits" and "added by hand" in order["why"]
    assert world.provider.charged == [FIRST, LATER, LATER] and await world.worried()
    await world.orders.approve(order["_id"], LATER, "operator", world.now)
    await world.turn(3)
    assert world.provider.charged == [FIRST, LATER, LATER, LATER]
