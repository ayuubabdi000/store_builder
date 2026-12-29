"""Only verified plan payments become money for servers, and each once (010, FR-901 to FR-904)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest

from store_builder.core.database import Database, HostingData
from store_builder.hosting.money import NotEnough
from tests.filled import Owner
from tests.integration.test_buying_credits import buyer, limits, open_page
from tests.integration.test_hosting_limits import ALL, servers
from tests.integration.test_hosting_limits import decide as set_limits
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_plans import buy, decide, offer, send
from tests.paying import Paying, paying

NOW = datetime(2027, 1, 1, tzinfo=UTC)


def test_a_confirmed_payment(inside: Owner, owner: Owner) -> None:
    set_limits(inside)
    plan = offer(inside)
    assert send(owner, plan).status_code == 201
    assert servers(inside)["money"]["free"] == 0  # the owner only said that they have paid
    assert decide(inside).status_code == 204
    seen = servers(inside)
    # Half of 9.99, rounded down.
    assert seen["money"]["free"] == seen["money"]["came_in"] == 499
    [entry] = seen["entries"]
    assert (entry["what"], entry["amount"], entry["why"]) == ("in", 499, "50 percent of a plan")
    # A name, an address, or an account is nowhere in the book.
    known = {"turn", "at", "what", "amount", "free_after", "reserved_after", "why"}
    assert set(entry) == known | {"can_give_back"}


def test_before_the_share_is_chosen_nothing_is_allocated(inside: Owner, owner: Owner) -> None:
    """BD-FIN-001. The plan itself begins as always."""
    buy(inside, owner, offer(inside))
    assert owner.client.get("/api/v1/account/plan").json()["state"] == "runs"
    assert servers(inside)["entries"] == []
    set_limits(inside)  # and it does not reach back
    assert servers(inside)["money"]["free"] == 0


def test_a_refused_payment(inside: Owner, owner: Owner) -> None:
    set_limits(inside)
    send(owner, offer(inside))
    assert decide(inside, "refused", "It did not arrive.").status_code == 204
    assert servers(inside)["entries"] == []


def test_another_currency(inside: Owner, owner: Owner) -> None:
    set_limits(inside)
    buy(inside, owner, offer(inside, currency="KES", price_minor=130_000))
    assert servers(inside)["entries"] == []


def test_a_payment_by_coin(paying: Paying) -> None:
    set_limits(paying.boss)
    payment_id = paying.open(paying.plan())
    paying.service.becomes(payment_id, "confirming")
    paying.tell(payment_id)
    paying.work()
    assert servers(paying.boss)["money"]["free"] == 0  # seen, and not proven
    paying.service.becomes(payment_id, "confirmed")
    for _ in range(3):  # the same news again and again
        paying.tell(payment_id)
        paying.work()
    assert servers(paying.boss)["money"]["free"] == 499
    assert len(servers(paying.boss)["entries"]) == 1


def test_bought_credits_never_count(buyer: Paying) -> None:
    set_limits(buyer.boss, share=100)
    payment_id = open_page(buyer)
    buyer.service.becomes(payment_id, "confirmed")
    buyer.tell(payment_id)
    buyer.work()
    assert len(buyer.records("credit_payments", {"state": "confirmed"})) == 1
    assert servers(buyer.boss)["entries"] == []


async def test_the_same_payment_twice(app_db: Database) -> None:
    data = HostingData(app_db)
    await data.set_limits(ALL, NOW)
    paid = {"_id": uuid4(), "currency": "USD", "price_minor": 1_000}

    async def earn() -> None:
        async with app_db.client.start_session() as session:
            await session.with_transaction(lambda one: data.earn(paid, NOW, one))

    await asyncio.gather(*(earn() for _ in range(5)))
    assert (await data.money())["free"] == 500 and len(await data.entries()) == 1


async def test_twenty_want_the_same_money(app_db: Database) -> None:
    data = HostingData(app_db)
    await data.change(NOW, "in:1", lambda book: book.earn(1_500, "in:1"))

    async def reserve(number: int) -> bool:
        key = f"reserve:{number}"
        try:
            await data.change(NOW, key, lambda book: book.reserve(1_000, key))
        except NotEnough:
            return False
        return True

    done = await asyncio.gather(*(reserve(number) for number in range(20)))
    assert sum(done) == 1
    money, entries = await data.money(), await data.entries()
    assert (money["free"], money["reserved"], money["turn"]) == (500, 1_000, 2)
    assert [one["turn"] for one in entries] == [2, 1]


async def test_a_change_that_stops_changes_nothing(app_db: Database) -> None:
    data = HostingData(app_db)
    await data.change(NOW, "in:1", lambda book: book.earn(1_000, "in:1"))

    def broken(book: Any) -> None:
        book.reserve(1_000, "reserve:1")
        raise RuntimeError("the program stops here")

    with pytest.raises(RuntimeError):
        await data.change(NOW, "reserve:1", broken)
    assert (await data.money())["free"] == 1_000 and len(await data.entries()) == 1
