"""What owners read before they pay, and what they may pay for, when there is room or not
(010, FR-908, FR-909). Nobody is asked for money that would bring them no place."""

# ruff: noqa: F401, F811 (the first line decides, and the fixtures come from other tests)

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from pydantic import SecretStr

# T850 builds it, and takes this line away. Then a missing part is an error again.
pytest.importorskip("store_builder.hosting.room", reason="T850 is not built yet")

from store_builder.core.database import (
    Database,
    HostingData,
    LeavingData,
    OrderData,
    PlaceData,
    ServerData,
)
from store_builder.hosting.approval import Wanted
from store_builder.hosting.offers import save_offers
from store_builder.hosting.orders import Buyer
from store_builder.hosting.pretend import MONTH, Pretend
from store_builder.hosting.room import tell_who_waits
from store_builder.sandbox.provider import MOST_SHOPS
from tests.filled import Owner, new_owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_places import add, online
from tests.integration.test_plans import LIMITS as OWNER_LIMITS
from tests.integration.test_plans import PLAN, decide, ends, offer, seen, send
from tests.paying import Paying, paying

NEED = 5_667  # of a server for three months, with taxes
LIMITS: dict[str, Any] = {
    "share": 50, "tax": 5, "highest_price": 2_500, "highest_month": 5_000, "most_places": 6,
    "allowed": [{"item_id": MONTH, "data_center_id": 19, "template_id": 1130}],
}  # fmt: skip


def now() -> datetime:
    return datetime.now(UTC)


class Town:
    """A main server with stores, a provider, and what the operator allows."""

    def __init__(self, app: FastAPI, inside: Owner) -> None:
        self.app, self.inside, self.db = app, inside, inside.db
        self.provider = Pretend()

    def call(self, function: Any, *args: Any) -> Any:
        return self.inside.call(function, *args)

    def fill(self, count: int = MOST_SHOPS) -> None:
        for _ in range(count):
            self.call(online, self.db)

    def allow(self, **changes: Any) -> None:
        async def work() -> None:
            await HostingData(self.db).set_limits({**LIMITS, **changes}, now())
            await HostingData(self.db).switch(True, now())

        self.call(work)

    def earn(self, amount: int, *, by_hand: bool = False) -> None:
        async def work() -> None:
            data, key = HostingData(self.db), f"entry:{now().timestamp()}"
            await data.change(now(), key, lambda book: book.earn(amount, key, by_hand=by_hand))

        self.call(work)

    def waiting(self) -> list[dict[str, Any]]:
        async def work() -> list[dict[str, Any]]:
            return await self.db["waiting_owners"].find().to_list()

        found: list[dict[str, Any]] = self.call(work)
        return found

    def another_server(self) -> None:
        async def work() -> None:
            name = await add(self.db, most=3)
            await self.db["servers"].update_one({"_id": name}, {"$set": {"seen_at": now()}})

        self.call(work)

    def plan(self, months: int, price: int, **more: Any) -> dict[str, Any]:
        name = f"{months} months for {price}"
        made: dict[str, Any] = offer(
            self.inside, name=name, months=months, price_minor=price, **more
        )
        return made


@pytest.fixture
def town(app: FastAPI, inside: Owner) -> Iterator[Town]:
    settings = app.state.settings
    before = {name: getattr(settings, name) for name in ("deployment_provider", "hosting_provider")}
    settings.deployment_provider, settings.hosting_provider = "server", "pretend"
    made = Town(app, inside)
    made.allow()
    made.call(save_offers, made.provider, HostingData(made.db), now())
    yield made
    for name, value in before.items():
        setattr(settings, name, value)


def offered(owner: Owner) -> list[tuple[int, int]]:
    return [(one["months"], one["price_minor"]) for one in seen(owner)["offers"]]


def reads(owner: Owner) -> tuple[str, int | None]:
    found = seen(owner)
    return found["room"], found["months_needed"]


def nothing_possible(town: Town, owner: Owner, plan: dict[str, Any]) -> None:
    """No payment is asked for, and none is taken from a page that was opened before."""
    assert reads(owner) == ("none", None) and offered(owner) == []
    assert code(send(owner, plan)) == "no_room"
    assert town.inside.client.get(f"{OP}/plan-payments").json() == []


# Before paying


def test_with_room_everything_is_offered(town: Town, owner: Owner) -> None:
    town.fill(MOST_SHOPS - 1)
    town.plan(1, 999), town.plan(12, 9_900)
    assert reads(owner) == ("free", None)
    assert offered(owner) == [(1, 999), (12, 9_900)]


def test_before_anything_was_published(town: Town, owner: Owner) -> None:
    town.plan(1, 999)
    assert reads(owner) == ("free", None) and offered(owner) == [(1, 999)]


def test_without_room_only_what_covers_a_server(town: Town, owner: Owner) -> None:
    """Half of a payment counts. One cent too little is too little."""
    town.fill()
    for months, price in (
        (1, 999), (3, 2 * NEED - 1), (3, 2 * NEED), (6, 30_000), (2, 90_000), (7, 91_000),
    ):  # fmt: skip
        town.plan(months, price)
    assert reads(owner) == ("upfront", 3)
    assert offered(owner) == [(3, 2 * NEED), (6, 30_000)]


@pytest.mark.parametrize("months", [3, 4, 5, 6])
def test_what_is_there_already_counts(town: Town, owner: Owner, months: int) -> None:
    town.fill()
    town.earn(5_000)  # so 6.67 are missing
    town.plan(months, 1_333), town.plan(months, 1_334)
    assert reads(owner) == ("upfront", months) and offered(owner) == [(months, 1_334)]


def test_the_shortest_that_is_enough(town: Town, owner: Owner) -> None:
    town.fill()
    town.plan(3, 5_000), town.plan(6, 12_000), town.plan(5, 11_500)
    assert reads(owner) == ("upfront", 5)


def _nothing(_: Town) -> None:
    """Six months at this price do not cover a server."""


NOT_POSSIBLE: dict[str, Callable[[Town], Any]] = {
    "the money is not enough": _nothing,
    "the share is not decided": lambda town: town.allow(share=None),
    "switched off": lambda town: town.call(HostingData(town.db).switch, False, now()),
    "own money needs a yes": lambda town: town.earn(NEED, by_hand=True),
    "the price is above the limit": lambda town: (town.earn(NEED), town.allow(highest_price=1)),
    "the month is above the limit": lambda town: (town.earn(NEED), town.allow(highest_month=1)),
    "nothing on the list is sold": lambda town: (
        town.earn(NEED),
        town.allow(allowed=[{"item_id": "gone", "data_center_id": 1, "template_id": 1}]),
    ),
    "the prices are too old": lambda town: (town.earn(NEED), town.call(age, town.db)),
    "a server is bought already": lambda town: (town.earn(NEED), town.call(order_now, town.db)),
}


async def age(db: Database) -> None:
    await db["hosting_offers"].update_one({}, {"$set": {"at": now() - timedelta(hours=25)}})


async def order_now(db: Database) -> None:
    """Its places are for those who wait already. Afterwards, there is room again."""
    offers = await HostingData(db).offers(now())
    assert offers
    wanted = Wanted(MONTH, 19, 1130)
    [found] = [one for one in offers["offers"] if one.item_id == MONTH]
    assert (await OrderData(db).begin(wanted, found, now())).result == "reserved"


@pytest.mark.parametrize("why", NOT_POSSIBLE)
def test_when_nothing_is_possible(town: Town, owner: Owner, why: str) -> None:
    town.fill()
    plan = town.plan(6, 1_000)
    NOT_POSSIBLE[why](town)
    nothing_possible(town, owner, plan)


@pytest.mark.parametrize("months", [1, 2, 7, 12])
def test_no_plan_of_a_fitting_length(town: Town, owner: Owner, months: int) -> None:
    town.fill()
    nothing_possible(town, owner, town.plan(months, 90_000))


def test_another_currency_is_no_money_for_servers(town: Town, owner: Owner) -> None:
    town.fill()
    nothing_possible(town, owner, town.plan(3, 9_000_000, currency="KES"))


def test_those_who_have_paid_come_first(town: Town, owner: Owner) -> None:
    """One place is free, and somebody has paid for it."""
    town.fill(MOST_SHOPS - 1)
    town.plan(1, 999)

    async def work() -> None:
        first = {"_id": town.inside.id, "at": now(), "paid": True}
        await town.db["waiting_owners"].insert_one(first)

    town.call(work)
    assert reads(owner) == ("none", None)


# Who needs no room


def test_a_store_that_is_online_keeps_its_place(town: Town, owner: Owner) -> None:
    """Paying for longer must never depend on room for somebody else."""
    town.plan(1, 999)
    owner.add_store("Zebra")
    town.fill(MOST_SHOPS - 1)
    assert reads(owner) == ("free", None) and offered(owner) == [(1, 999)]


def test_a_plan_that_runs_can_be_made_longer(town: Town, owner: Owner) -> None:
    plan = town.plan(1, 999)
    assert send(owner, plan).status_code == 201 and decide(town.inside).status_code == 204
    town.fill()
    ends(owner, 5)
    assert reads(owner) == ("free", None) and offered(owner) == [(1, 999)]
    ends(owner, -5)  # late, and the stores are still online
    assert reads(owner) == ("free", None)


def test_coming_back_after_the_end_needs_room(town: Town, owner: Owner) -> None:
    town.plan(1, 999)

    async def stopped() -> None:
        then = now() - timedelta(days=30)
        plan = {"name": "Small", "limits": OWNER_LIMITS, "since": then, "paid_until": then}
        plan |= {"warned": [], "stopped": True}
        await town.db["users"].update_one({"_id": owner.id}, {"$set": {"plan": plan}})

    town.call(stopped)
    town.fill()
    assert reads(owner) == ("none", None)


# Paying


def test_from_paying_to_the_order(town: Town, owner: Owner) -> None:
    """The money is reserved, and the owner is first in line."""
    town.fill()
    plan = town.plan(3, 2 * NEED)
    assert send(owner, plan).status_code == 201
    assert town.waiting() == []  # only said, and not proven
    assert decide(town.inside).status_code == 204
    [one] = town.waiting()
    assert (one["_id"], one["paid"]) == (owner.id, True)
    assert seen(owner)["waits"] == "paid"
    [shown] = town.inside.client.get(f"{OP}/servers").json()["waiting"]
    assert (shown["email"], shown["paid"]) == (owner.email, True)
    settings = town.app.state.settings.model_copy(
        update={
            "hosting_secret": SecretStr("an-invented-secret-that-is-long-enough"),
            "hosting_address": "203.0.113.7",
            "hosting_version": "1",
        }
    )
    db = town.db
    buyer = Buyer(
        OrderData(db), ServerData(db), PlaceData(db), HostingData(db), town.provider, settings
    )
    town.call(buyer.look_for_need, now())
    [order] = town.inside.client.get(f"{OP}/servers").json()["orders"]
    assert (order["state"], order["needed"]) == ("reserved", NEED)


def test_paying_with_a_coin(town: Town, paying: Paying) -> None:
    town.fill()
    small, large = paying.plan(), paying.plan(name="Large", months=3, price_minor=2 * NEED)
    assert code(paying.start(small)) == "no_room"
    assert paying.records("checkouts") == []
    payment_id = paying.open(large)
    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    paying.work()
    assert paying.seen()["waits"] == "paid" and len(town.waiting()) == 1


def test_somebody_else_was_faster(town: Town, owner: Owner) -> None:
    """There was room before paying, and none afterwards. So it is looked at again (FR-908)."""
    town.fill(MOST_SHOPS - 1)
    plan = town.plan(1, 999)
    assert reads(owner)[0] == "free" and send(owner, plan).status_code == 201
    town.fill(1)
    assert decide(town.inside).status_code == 204
    found = seen(owner)
    assert (found["state"], found["waits"]) == ("runs", "paid")  # what was paid for begins
    assert [one["_id"] for one in town.waiting()] == [owner.id]


def test_with_room_nobody_waits(town: Town, owner: Owner) -> None:
    plan = town.plan(1, 999)
    send(owner, plan), decide(town.inside)
    assert town.waiting() == [] and seen(owner)["waits"] is None


def test_paying_twice_waits_once(town: Town, owner: Owner) -> None:
    town.fill()
    plan = town.plan(3, 2 * NEED)
    for reference in ("TX-11111", "TX-22222"):
        assert send(owner, plan, reference).status_code == 201
        assert decide(town.inside).status_code == 204
    assert len(town.waiting()) == 1


def test_a_place_ends_the_waiting(town: Town, owner: Owner) -> None:
    town.fill()
    send(owner, town.plan(3, 2 * NEED)), decide(town.inside)
    town.another_server()
    store = owner.add_store("Zebra", online=False)
    town.call(PlaceData(town.db).take, store.id, MOST_SHOPS, now())
    assert town.waiting() == [] and seen(owner)["waits"] is None


# The list of those who want to know


def test_to_be_told_when_there_is_room(town: Town, owner: Owner) -> None:
    town.fill()
    assert seen(owner)["waits"] is None
    for _ in range(2):
        answer = owner.post(f"{PLAN}/wait")
        assert answer.status_code == 200 and answer.json()["waits"] == "told"
    [one] = town.waiting()
    assert one["paid"] is False
    assert owner.client.delete(f"{PLAN}/wait").json()["waits"] is None
    assert town.waiting() == []
    assert owner.client.delete(f"{PLAN}/wait").status_code == 200  # safe to repeat


def test_nobody_waits_for_what_is_there(town: Town, owner: Owner) -> None:
    assert code(owner.post(f"{PLAN}/wait")) == "room_free" and town.waiting() == []


def test_who_has_paid_cannot_leave_the_list_by_mistake(town: Town, owner: Owner) -> None:
    town.fill()
    owner.post(f"{PLAN}/wait")
    send(owner, town.plan(3, 2 * NEED)), decide(town.inside)
    [one] = town.waiting()
    assert one["paid"] is True  # the same entry, and now first in line
    for _ in (owner.client.delete(f"{PLAN}/wait"), owner.post(f"{PLAN}/wait")):
        assert seen(owner)["waits"] == "paid"


def messages(town: Town) -> list[str]:
    async def work() -> list[str]:
        found = await town.db["messages"].find({"kind": "room"}).to_list()
        return [one["email"] for one in found]

    found: list[str] = town.call(work)
    return found


def test_the_message_comes_once(app: FastAPI, client: Any, town: Town, owner: Owner) -> None:
    town.fill()
    second = new_owner(app, client, "bashir@example.com")
    owner.post(f"{PLAN}/wait"), second.post(f"{PLAN}/wait")
    data = PlaceData(town.db)
    assert town.call(tell_who_waits, data, now(), True) == 0 and messages(town) == []
    town.another_server()
    assert town.call(tell_who_waits, data, now(), True) == 2
    assert town.call(tell_who_waits, data, now(), True) == 0
    assert sorted(messages(town)) == sorted([owner.email, second.email])
    # If it is full again, they can ask once more, and are told once more.
    owner.post(f"{PLAN}/wait")
    assert len(messages(town)) == 2


def test_without_an_email_service_the_page_says_it(town: Town, owner: Owner) -> None:
    town.fill()
    owner.post(f"{PLAN}/wait")
    town.another_server()
    town.call(tell_who_waits, PlaceData(town.db), now(), False)
    assert messages(town) == [] and reads(owner)[0] == "free"


def test_nobody_else(client: Any) -> None:
    for method in ("POST", "DELETE"):
        assert client.request(method, f"{PLAN}/wait").status_code == 401


def test_a_deleted_account_waits_for_nothing(town: Town, owner: Owner) -> None:
    town.fill()
    owner.post(f"{PLAN}/wait")
    assert len(town.waiting()) == 1
    town.call(forget, town.db, owner)
    assert town.waiting() == []


async def forget(db: Database, owner: Owner) -> None:
    await LeavingData(db)._delete_account(owner.id)


# What stays as it is


def test_without_a_provider_plans_are_sold_as_before(town: Town, owner: Owner) -> None:
    """NFR-905. The page may say that it is full, and nothing else changes."""
    town.app.state.settings.hosting_provider = "off"
    town.fill()
    plan = town.plan(1, 999)
    assert reads(owner) == ("none", None) and offered(owner) == [(1, 999)]
    assert send(owner, plan).status_code == 201 and decide(town.inside).status_code == 204
    assert town.waiting() == [] and seen(owner)["state"] == "runs"


def test_where_stores_do_not_go_to_our_servers(town: Town, owner: Owner) -> None:
    town.app.state.settings.deployment_provider = "fake"
    town.fill()
    town.plan(1, 999)
    assert reads(owner) == ("free", None) and offered(owner) == [(1, 999)]


def test_owners_read_nothing_about_the_operators_money(town: Town, owner: Owner) -> None:
    town.fill()
    town.earn(1_234)
    town.plan(3, 90_000)
    text = owner.client.get(PLAN).text
    for word in ("1234", "4433", str(NEED), MONTH, "share", "server_id", "provider"):
        assert word not in text, word
