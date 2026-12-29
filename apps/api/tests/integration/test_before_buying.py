"""What must be true before a server is bought, and what the operator's yes can and cannot do
(010, FR-910, FR-911, FR-913, FR-928 to FR-930, BD-INF-001, BD-FIN-001).

A server is needed or not: that is decided elsewhere. Here it is only about the right to spend.
Nothing in here is sent to a provider.
"""

# ruff: noqa: F401, F811 (the first line decides, and the fixtures come from other tests)

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

# T846 builds it, and takes this line away. Then a missing part is an error again.
pytest.importorskip("store_builder.hosting.approval", reason="T846 is not built yet")

from store_builder.hosting.approval import Wanted, bill_of, cost_of

from store_builder.core.database import Database, HostingData, OrderData
from store_builder.hosting.base import Offer
from store_builder.hosting.limits import NEEDED
from tests.filled import Owner
from tests.integration.test_hosting_limits import decide as set_limits
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_plans import decide, offer, send

NOW = datetime(2027, 1, 1, tzinfo=UTC)  # the first moment of a month
WANTED = Wanted(item_id="example-kvm2-usd-1m", data_center_id=19, template_id=1130)
OFFER = Offer(WANTED.item_id, "KVM 2", 1_799, 899, 1, 8_192, 102_400, 2)
BILL, NEED = 1_889, 5_667  # 17.99 with 5 percent, rounded up, and three times 17.99 with it
LIMITS: dict[str, Any] = {
    "share": 50, "tax": 5, "highest_price": 2_500, "highest_month": 5_000, "most_places": 6,
    "allowed": [{"item_id": WANTED.item_id, "data_center_id": 19, "template_id": 1130}],
}  # fmt: skip


async def ready(db: Database, customers: int = NEED, own: int = 0, **limits: Any) -> OrderData:
    """Everything is decided and switched on, and so much money is there."""
    data = HostingData(db)
    await data.set_limits({**LIMITS, **limits}, NOW)
    assert await data.switch(True, NOW) == []
    if customers:
        await data.change(NOW, "in:1", lambda book: book.earn(customers, "in:1"))
    if own:
        await data.change(NOW, "own", lambda book: book.earn(own, "own", by_hand=True))
    return OrderData(db)


async def money(db: Database) -> tuple[int, int]:
    found = await HostingData(db).money()
    return found["free"], found["reserved"]


async def orders(db: Database) -> list[dict[str, Any]]:
    return await db["server_orders"].find().sort("created_at", 1).to_list()


# What it costs


def test_the_cost_of_three_months() -> None:
    assert cost_of(OFFER, 5) == NEED  # the first month is cheaper, and that does not count
    assert cost_of(OFFER, 0) == 5_397
    assert cost_of(replace(OFFER, price=1, first_price=0), 1) == 4  # 3.03 cents, rounded up
    assert cost_of(replace(OFFER, price=10_000, months=2), 0) == 20_000  # two periods cover three
    assert cost_of(replace(OFFER, price=10_000, months=12), 0) == 10_000
    # A first period that is dearer has to be paid, too.
    assert cost_of(replace(OFFER, first_price=2_000), 0) == 2_000 + 2 * 1_799


def test_one_bill() -> None:
    """What the provider takes at once, at most."""
    assert bill_of(OFFER, 5) == BILL
    assert bill_of(replace(OFFER, first_price=2_000), 0) == 2_000
    assert bill_of(replace(OFFER, price=10_000, months=12), 5) == 10_500


# All six are true


async def test_all_true(app_db: Database) -> None:
    done = await (await ready(app_db)).begin(WANTED, OFFER, NOW)
    assert (done.result, done.why) == ("reserved", ())
    assert await money(app_db) == (0, NEED)
    [order] = await orders(app_db)
    assert done.order and done.order["_id"] == order["_id"]
    assert (order["kind"], order["state"], order["open"]) == ("buy", "reserved", "buy")
    assert (order["item_id"], order["data_center_id"], order["template_id"]) == (
        WANTED.item_id, 19, 1130,
    )  # fmt: skip
    assert (order["price"], order["needed"], order["held"]) == (1_799, NEED, NEED)
    assert order["hostname"] == f"sb-{order['_id'].hex[:12]}" and order["tries"] == 0
    assert "approved_by" not in order  # by itself, within the limits
    # It is reserved for exactly this order.
    [entry] = await app_db["server_money"].find({"what": "reserved"}).to_list()
    assert (entry["key"], entry["order_id"]) == (f"reserve:{order['_id']}", order["_id"])
    assert entry["amount"] == NEED


# Each of the six is broken alone


async def nothing_happened(db: Database, before: tuple[int, int]) -> None:
    assert await money(db) == before and await orders(db) == []
    assert await db["server_money"].count_documents({"what": "reserved"}) == 0


def test_1_a_payment_that_is_only_reported(inside: Owner, owner: Owner) -> None:
    """The owner says that they have paid. Before the operator says so, it buys nothing."""
    assert set_limits(inside, **LIMITS).status_code == 200

    async def begin() -> str:
        await HostingData(inside.db).switch(True, NOW)
        return (await OrderData(inside.db).begin(WANTED, OFFER, NOW)).result

    assert send(owner, offer(inside, price_minor=2 * NEED)).status_code == 201
    assert inside.call(begin) == "refused"
    assert decide(inside).status_code == 204
    assert inside.call(begin) == "reserved"


async def test_1_money_that_is_in_no_entry(app_db: Database) -> None:
    """A sum that no payment explains is a mistake, or somebody's hand in the database."""
    for wrong in ({"free": 99_999}, {"reserved": 5}, {"turn": 7}):
        data = await ready(app_db)
        await app_db["hosting_money"].update_one({"_id": "money"}, {"$set": wrong})
        done = await data.begin(WANTED, OFFER, NOW)
        assert (done.result, done.why) == ("refused", ("book_wrong",))
        assert await orders(app_db) == []
        await app_db["hosting_money"].delete_many({})
        await app_db["server_money"].delete_many({})


async def test_2_one_cent_too_little(app_db: Database) -> None:
    data = await ready(app_db, customers=NEED - 1)
    done = await data.begin(WANTED, OFFER, NOW)
    assert (done.result, done.why, done.order) == ("refused", ("not_covered",), None)
    await nothing_happened(app_db, (NEED - 1, 0))


async def test_2_money_that_went_back(app_db: Database) -> None:
    data = await ready(app_db)
    await HostingData(app_db).change(NOW, "back:1", lambda book: book.back(NEED + 1, "back:1"))
    assert (await data.begin(WANTED, OFFER, NOW)).why == ("not_covered",)
    await nothing_happened(app_db, (-1, 0))


async def test_3_money_that_is_reserved_for_something_else(app_db: Database) -> None:
    data = await ready(app_db, customers=2 * NEED - 1)
    key = "reserve:other"
    await HostingData(app_db).change(NOW, key, lambda book: book.reserve(NEED, key))
    assert (await data.begin(WANTED, OFFER, NOW)).why == ("not_covered",)
    assert await money(app_db) == (NEED - 1, NEED) and await orders(app_db) == []


async def waits(db: Database, done: Any, *why: str) -> dict[str, Any]:
    """The money is there, and nothing is reserved before the yes."""
    assert (done.result, done.why) == ("waits", why)
    [order] = [one for one in await orders(db) if one["kind"] == "buy"]
    assert (order["state"], order["needed"]) == ("waits", done.order["needed"])
    assert not order.get("held") and "approved_by" not in order
    # The operator reads it on the page, so it is a sentence and not a code.
    assert order["why"].endswith(".") and "_" not in order["why"]
    assert (await money(db))[1] == 0 or len(await orders(db)) > 1
    return order


async def test_4_a_price_above_the_limit(app_db: Database) -> None:
    data = await ready(app_db, highest_price=BILL - 1)
    await waits(app_db, await data.begin(WANTED, OFFER, NOW), "price_above")


async def test_4_a_price_at_the_limit(app_db: Database) -> None:
    data = await ready(app_db, highest_price=BILL)
    assert (await data.begin(WANTED, OFFER, NOW)).result == "reserved"


async def test_4_a_year_is_compared_by_the_month(app_db: Database) -> None:
    """The limit of one server is for a month, and that of all servers for what is taken at once."""
    year = replace(OFFER, price=12 * 1_799, first_price=12 * 899, months=12)
    data = await ready(app_db, 12 * NEED, highest_price=BILL, highest_month=12 * BILL)
    assert (await data.begin(WANTED, year, NOW)).result == "reserved"


async def test_4_a_year_above_the_month(app_db: Database) -> None:
    year = replace(OFFER, price=12 * 1_799, first_price=12 * 899, months=12)
    data = await ready(app_db, 12 * NEED)
    await waits(app_db, await data.begin(WANTED, year, NOW), "month_above")


@pytest.mark.parametrize(("spent", "result"), [(5_000 - BILL, "reserved"), (5_001 - BILL, "waits")])
async def test_4_the_sum_of_one_month(app_db: Database, spent: int, result: str) -> None:
    data = await ready(app_db, NEED + spent)
    await spend(app_db, spent, NOW)
    done = await data.begin(WANTED, OFFER, NOW + timedelta(days=30, hours=23))
    assert (done.result, done.why) == (result, () if result == "reserved" else ("month_above",))


async def test_4_the_month_before_does_not_count(app_db: Database) -> None:
    data = await ready(app_db, NEED + 4_999)
    await spend(app_db, 4_999, NOW - timedelta(seconds=1))
    assert (await data.begin(WANTED, OFFER, NOW)).result == "reserved"


async def spend(db: Database, amount: int, at: datetime) -> None:
    def work(book: Any) -> None:
        book.reserve(amount, "reserve:old")
        book.spend(amount, "spend:old", amount)

    await HostingData(db).change(at, "reserve:old", work)


async def test_4_a_renewal_that_will_be_charged_counts(app_db: Database) -> None:
    """It is on its way, and not in the book yet. Afterwards it is, and counts only once."""
    data = await ready(app_db, highest_month=2 * BILL - 1)
    renewal = {
        "_id": uuid4(), "kind": "renew", "open": "renew:1", "state": "sending", "tries": 1,
        "item_id": WANTED.item_id, "price": 1_799, "needed": BILL, "held": BILL,
        "hostname": "sb-renewal", "created_at": NOW, "updated_at": NOW,
    }  # fmt: skip
    await app_db["server_orders"].insert_one(renewal)
    await waits(app_db, await data.begin(WANTED, OFFER, NOW), "month_above")
    await app_db["server_orders"].delete_many({"kind": "buy"})
    await app_db["server_orders"].update_one({"kind": "renew"}, {"$set": {"total": BILL}})
    assert (await data.begin(WANTED, OFFER, NOW)).result == "reserved"


@pytest.mark.parametrize(
    "change", [{"item_id": "example-kvm8"}, {"data_center_id": 20}, {"template_id": 1131}]
)
async def test_5_something_that_is_not_on_the_list(app_db: Database, change: Any) -> None:
    data = await ready(app_db)
    wanted = replace(WANTED, **change)
    done = await data.begin(wanted, replace(OFFER, item_id=wanted.item_id), NOW)
    await waits(app_db, done, "not_allowed")


async def test_5_a_mixture_of_two_entries_is_not_on_the_list(app_db: Database) -> None:
    second = {"item_id": "example-kvm8", "data_center_id": 20, "template_id": 1131}
    data = await ready(app_db, allowed=[*LIMITS["allowed"], second])
    done = await data.begin(replace(WANTED, data_center_id=20), OFFER, NOW)
    await waits(app_db, done, "not_allowed")


async def test_5_the_offer_has_to_be_the_one_that_is_wanted(app_db: Database) -> None:
    """Otherwise the price of a small server would count for a large one."""
    data = await ready(app_db)
    with pytest.raises(ValueError):
        await data.begin(WANTED, replace(OFFER, item_id="example-kvm8"), NOW)
    await nothing_happened(app_db, (NEED, 0))


async def test_5_a_size_that_nobody_knows(app_db: Database) -> None:
    """Hostinger's description does not promise it. So the program does not buy it by itself."""
    data = await ready(app_db)
    await waits(
        app_db, await data.begin(WANTED, replace(OFFER, memory_mb=None), NOW), "size_unknown"
    )


async def test_5_a_size_without_any_place(app_db: Database) -> None:
    data = await ready(app_db)
    done = await data.begin(WANTED, replace(OFFER, memory_mb=2_048), NOW)
    assert (done.result, done.why) == ("refused", ("no_places",))
    await nothing_happened(app_db, (NEED, 0))


async def test_6_the_only_order_for_this_need(app_db: Database) -> None:
    data = await ready(app_db, 3 * NEED)
    assert (await data.begin(WANTED, OFFER, NOW)).result == "reserved"
    for state in ("waits", "sending", "paying", "bought", "setting_up", "testing", "unclear"):
        await app_db["server_orders"].update_one({}, {"$set": {"state": state}})
        done = await data.begin(WANTED, OFFER, NOW)
        assert (done.result, done.why) == ("refused", ("another_order",))
    assert await money(app_db) == (2 * NEED, NEED) and len(await orders(app_db)) == 1
    over = {"$set": {"state": "done"}, "$unset": {"open": 1}}
    await app_db["server_orders"].update_one({}, over)
    assert (await data.begin(WANTED, OFFER, NOW)).result == "reserved"  # another need


async def test_6_twenty_at_the_same_moment(app_db: Database) -> None:
    data = await ready(app_db, 20 * NEED, highest_month=100_000)
    found = await asyncio.gather(*(data.begin(WANTED, OFFER, NOW) for _ in range(20)))
    results = [one.result for one in found]
    assert results.count("reserved") == 1 and results.count("refused") == 19
    assert await money(app_db) == (19 * NEED, NEED) and len(await orders(app_db)) == 1


# Several at once


async def test_all_reasons_are_said(app_db: Database) -> None:
    data = await ready(app_db, highest_price=1, highest_month=1)
    wanted = replace(WANTED, data_center_id=20)
    done = await data.begin(wanted, OFFER, NOW)
    order = await waits(app_db, done, "price_above", "month_above", "not_allowed")
    assert order["why"].count(".") >= 3


async def test_without_money_no_limit_is_asked_about(app_db: Database) -> None:
    data = await ready(app_db, customers=1, highest_price=1)
    done = await data.begin(WANTED, OFFER, NOW)
    assert (done.result, done.why) == ("refused", ("not_covered",))
    await nothing_happened(app_db, (1, 0))


# Decisions of the operator


@pytest.mark.parametrize("name", NEEDED)
async def test_a_missing_decision(app_db: Database, name: str) -> None:
    """BD-FIN-001 and FR-928. Also if somebody has switched it on in the database."""
    data = await ready(app_db)
    await app_db["hosting_limits"].update_one({}, {"$unset": {name: 1}})
    done = await data.begin(WANTED, OFFER, NOW)
    assert (done.result, done.why) == ("refused", ("undecided",))
    await nothing_happened(app_db, (NEED, 0))


async def test_switched_off(app_db: Database) -> None:
    data = await ready(app_db)
    await HostingData(app_db).switch(False, NOW)
    assert (await data.begin(WANTED, OFFER, NOW)).why == ("off",)
    await app_db["hosting_limits"].delete_many({})  # nothing was ever decided
    assert (await data.begin(WANTED, OFFER, NOW)).result == "refused"
    await nothing_happened(app_db, (NEED, 0))


# Money that the operator has added by hand (decided on 2026-12-29)


@pytest.mark.parametrize(("customers", "own"), [(0, NEED), (NEED - 1, 1), (3_000, 90_000)])
async def test_own_money_only_with_a_yes(app_db: Database, customers: int, own: int) -> None:
    data = await ready(app_db, customers, own)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "own_money")
    done = await data.approve(order["_id"], NEED, "operator", NOW)
    assert done.result == "reserved" and await money(app_db) == (customers + own - NEED, NEED)


async def test_money_of_customers_is_used_first(app_db: Database) -> None:
    data = await ready(app_db, NEED, own=1_000)
    assert (await data.begin(WANTED, OFFER, NOW)).result == "reserved"


async def test_what_customers_pay_later_replaces_own_money(app_db: Database) -> None:
    data = await ready(app_db, 0, own=NEED)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "own_money")
    await HostingData(app_db).change(NOW, "in:2", lambda book: book.earn(NEED, "in:2"))
    await app_db["server_orders"].delete_one({"_id": order["_id"]})
    assert (await data.begin(WANTED, OFFER, NOW)).result == "reserved"
    assert await money(app_db) == (NEED, NEED)


# The operator's yes


async def test_a_yes_with_money(app_db: Database) -> None:
    data = await ready(app_db, highest_price=1)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "price_above")
    later = NOW + timedelta(hours=1)
    done = await data.approve(order["_id"], NEED, "operator", later)
    assert done.result == "reserved" and await money(app_db) == (0, NEED)
    [after] = await orders(app_db)
    assert (after["state"], after["held"], after["open"]) == ("reserved", NEED, "buy")
    assert (after["approved_by"], after["approved_at"]) == ("operator", later)
    # It is for exactly what was read, and changes no limit.
    for name in ("item_id", "data_center_id", "template_id", "price", "needed", "hostname"):
        assert after[name] == order[name]
    assert (await HostingData(app_db).limits())["highest_price"] == 1


async def test_a_yes_without_money(app_db: Database) -> None:
    """Nobody can approve it, not even the operator."""
    data = await ready(app_db, highest_price=1)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "price_above")
    await HostingData(app_db).change(NOW, "back:1", lambda book: book.back(1, "back:1"))
    done = await data.approve(order["_id"], NEED, "operator", NOW)
    assert (done.result, done.why) == ("refused", ("not_covered",))
    [after] = await orders(app_db)
    assert after["state"] == "waits" and "approved_by" not in after
    assert await money(app_db) == (NEED - 1, 0)
    # As soon as the money is there, the same order can be approved.
    await HostingData(app_db).change(NOW, "in:2", lambda book: book.earn(1, "in:2"))
    assert (await data.approve(order["_id"], NEED, "operator", NOW)).result == "reserved"


@pytest.mark.parametrize("read", [NEED - 1, NEED + 1, 0, 1_799])
async def test_a_yes_to_another_amount(app_db: Database, read: int) -> None:
    data = await ready(app_db, highest_price=1)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "price_above")
    done = await data.approve(order["_id"], read, "operator", NOW)
    assert (done.result, done.why) == ("refused", ("changed",))
    assert await money(app_db) == (NEED, 0)


async def test_a_yes_that_is_pressed_many_times(app_db: Database) -> None:
    data = await ready(app_db, 3 * NEED, highest_price=1)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "price_above")
    asked = (data.approve(order["_id"], NEED, "operator", NOW) for _ in range(10))
    results = [one.result for one in await asyncio.gather(*asked)]
    assert results.count("reserved") == 1 and results.count("refused") == 9
    assert await money(app_db) == (2 * NEED, NEED)


async def test_a_yes_when_it_is_switched_off(app_db: Database) -> None:
    """FR-930: off counts at once, also for what waits."""
    data = await ready(app_db, highest_price=1)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "price_above")
    await HostingData(app_db).switch(False, NOW)
    assert (await data.approve(order["_id"], NEED, "operator", NOW)).why == ("off",)
    await HostingData(app_db).set_limits({**LIMITS, "share": None}, NOW)
    assert (await data.approve(order["_id"], NEED, "operator", NOW)).result == "refused"
    assert await money(app_db) == (NEED, 0)


async def test_a_yes_to_what_does_not_wait(app_db: Database) -> None:
    data = await ready(app_db, 3 * NEED)
    order = (await data.begin(WANTED, OFFER, NOW)).order
    assert order
    for which in (order["_id"], uuid4()):
        done = await data.approve(which, NEED, "operator", NOW)
        assert (done.result, done.why) == ("refused", ("not_waiting",))
    assert await money(app_db) == (2 * NEED, NEED)


async def test_a_yes_and_a_wrong_book(app_db: Database) -> None:
    data = await ready(app_db, highest_price=1)
    order = await waits(app_db, await data.begin(WANTED, OFFER, NOW), "price_above")
    await app_db["hosting_money"].update_one({}, {"$set": {"free": 10 * NEED}})
    done = await data.approve(order["_id"], NEED, "operator", NOW)
    assert (done.result, done.why) == ("refused", ("book_wrong",))
