"""The dashboard: every number compared with a calculation by hand (FR-208 to FR-212)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.commerce.overview import overview_of
from store_builder.core.database import StoreData
from tests.filled import Owner, Store, new_owner
from tests.security.test_store_isolation import EXAMPLES

NOW = datetime(2026, 12, 27, 15, 0, tzinfo=UTC)  # a Sunday, 18:00 in Mogadishu
HOME = "Africa/Mogadishu"  # three hours ahead, without summer time
CANDLE, WAX, WRAP = uuid4(), uuid4(), uuid4()


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


@pytest.fixture
def honey(owner: Owner) -> Store:
    store = owner.add_store("Honey")

    async def empty() -> None:
        await owner.db["orders"].delete_many({"store_id": store.id})

    owner.call(empty)
    return store


def order(owner: Owner, store: Store, number: int, at: datetime, *lines: tuple[UUID, str, int, int],
          state: str | None = "new") -> None:  # fmt: skip
    """Each line is a product, its name, the pieces, and the price of one."""
    items = [
        {
            "product_id": product, "variant_id": None, "product_name": name, "variant_label": "",
            "unit_price_minor": price, "quantity": pieces, "line_total_minor": price * pieces,
        }
        for product, name, pieces, price in lines
    ]  # fmt: skip
    record = {
        **EXAMPLES["orders"], "_id": uuid4(), "store_id": store.id, "cart_id": uuid4(),
        "number": number, "created_at": at, "items": items,
        "total_minor": sum(one["line_total_minor"] for one in items),
        **({"state": state, "revision": 1} if state else {}),
    }  # fmt: skip

    async def add() -> None:
        await owner.db["orders"].insert_one(record)

    owner.call(add)


def seen(owner: Owner, store: Store, days: Any = 7, zone: str = HOME, now: datetime = NOW) -> Any:
    found = owner.call(overview_of, StoreData(owner.db, store.id), days, zone, now)
    return found.model_dump(mode="json")


def test_a_week_by_hand(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, NOW - timedelta(days=9), (CANDLE, "Candle", 5, 1000))  # 5000 before
    order(owner, honey, 2, NOW - timedelta(days=8), (WAX, "Wax", 1, 700), state="canceled")
    order(owner, honey, 3, NOW - timedelta(days=3), (CANDLE, "Candle", 2, 1000), state="done")
    order(owner, honey, 4, NOW - timedelta(days=3), (WAX, "Wax", 1, 700), (WRAP, "Wrap", 3, 100))
    order(owner, honey, 5, NOW - timedelta(days=1), (WRAP, "Wrap", 9, 100), state="canceled")
    order(owner, honey, 6, NOW - timedelta(hours=1), (CANDLE, "Morning candle", 1, 1200))
    week = seen(owner, honey)
    assert week["published"] is True and week["currency"] == "USD"
    assert week["sales"] == {"now": 2000 + 1000 + 1200, "before": 5000}
    assert week["orders"] == {"now": 3, "before": 1}
    assert [one["day"] for one in week["by_day"]] == [f"2026-12-{n}" for n in range(21, 28)]
    assert [one["sales"] for one in week["by_day"]] == [0, 0, 0, 3000, 0, 0, 1200]
    assert [one["orders"] for one in week["by_day"]] == [0, 0, 0, 2, 0, 0, 1]
    # By pieces, then by sum, with the name of the newest order.
    assert [(one["name"], one["pieces"], one["sales"]) for one in week["best_sellers"]] == [
        ("Morning candle", 3, 3200), ("Wrap", 3, 300), ("Wax", 1, 700),
    ]  # fmt: skip
    assert [one["number"] for one in week["latest"]] == [6, 5, 4, 3, 2]
    assert [one["state"] for one in week["latest"]][:2] == ["new", "canceled"]
    assert week["attention"] == {
        "new_orders": 3,
        "sold_out": 0,
        "almost_sold_out": 0,
        "waiting": None,
    }

    month = seen(owner, honey, 30)
    assert month["sales"] == {"now": 4200 + 5000, "before": 0} and len(month["by_day"]) == 30
    assert month["by_day"][0]["day"] == "2026-11-28"
    assert sum(one["sales"] for one in month["by_day"]) == month["sales"]["now"]


def test_a_day_begins_at_the_owners_midnight(owner: Owner, honey: Store) -> None:
    midnight = datetime(2026, 12, 26, 21, 0, tzinfo=UTC)  # in Mogadishu it is the 27th now
    order(owner, honey, 1, midnight - timedelta(milliseconds=1), (CANDLE, "Candle", 1, 100))
    order(owner, honey, 2, midnight, (CANDLE, "Candle", 1, 1000))
    here = {one["day"]: one["sales"] for one in seen(owner, honey)["by_day"]}
    assert (here["2026-12-26"], here["2026-12-27"]) == (100, 1000)
    world = {one["day"]: one["sales"] for one in seen(owner, honey, zone="UTC")["by_day"]}
    assert (world["2026-12-26"], world["2026-12-27"]) == (1100, 0)
    # On the other side of the world it is still the 26th.
    late = datetime(2026, 12, 27, 5, 0, tzinfo=UTC)
    there = seen(owner, honey, zone="America/Los_Angeles", now=late)["by_day"]
    assert there[-1] == {"day": "2026-12-26", "sales": 1100, "orders": 2}


def test_the_edges_of_the_two_periods(owner: Owner, honey: Store) -> None:
    first = datetime(2026, 12, 20, 21, 0, tzinfo=UTC)  # the 21st begins
    moment = timedelta(milliseconds=1)
    for number, at in enumerate(
        (first - timedelta(days=7) - moment, first - timedelta(days=7), first - moment, first), 1
    ):
        order(owner, honey, number, at, (CANDLE, "Candle", 1, 10**number))
    assert seen(owner, honey)["sales"] == {"now": 10_000, "before": 1100}


def test_when_the_clocks_change(owner: Owner, honey: Store) -> None:
    """In Berlin, March 29, 2026 has only 23 hours."""
    order(owner, honey, 1, datetime(2026, 3, 28, 23, 0, tzinfo=UTC), (CANDLE, "Candle", 1, 100))
    order(owner, honey, 2, datetime(2026, 3, 29, 22, 0, tzinfo=UTC), (CANDLE, "Candle", 1, 1000))
    now = datetime(2026, 3, 30, 12, 0, tzinfo=UTC)
    days = seen(owner, honey, zone="Europe/Berlin", now=now)["by_day"]
    assert len({one["day"] for one in days}) == 7
    assert [one["sales"] for one in days][-2:] == [100, 1000]


def test_canceling_changes_every_number(owner: Owner, honey: Store) -> None:
    at = datetime.now(UTC)
    order(owner, honey, 1, at, (CANDLE, "Candle", 2, 1000), state=None)  # from before the states
    order(owner, honey, 2, at, (WAX, "Wax", 1, 700))
    path = f"{honey.path}/overview?zone={HOME}"
    for days in (7, 30):
        answer = owner.client.get(f"{path}&days={days}")
        assert answer.status_code == 200, answer.text
        assert answer.json()["days"] == len(answer.json()["by_day"]) == days
    before = owner.client.get(path).json()
    assert before["sales"]["now"] == 2700 and before["attention"]["new_orders"] == 2
    body = {"state": "canceled", "revision": 1}
    assert owner.post(f"{honey.path}/orders/1/state", body).status_code == 200
    after = owner.client.get(path).json()
    assert (after["sales"]["now"], after["orders"]["now"]) == (700, 1)
    assert after["by_day"][-1]["sales"] == 700
    assert [one["name"] for one in after["best_sellers"]] == ["Wax"]
    assert after["attention"]["new_orders"] == 1


def test_only_five_of_each(owner: Owner, honey: Store) -> None:
    for number in range(1, 8):
        order(owner, honey, number, NOW, (uuid4(), f"Product {number}", number, 100))
    found = seen(owner, honey)
    assert [one["name"] for one in found["best_sellers"]] == [
        f"Product {n}" for n in (7, 6, 5, 4, 3)
    ]
    assert [one["number"] for one in found["latest"]] == [7, 6, 5, 4, 3]


def test_without_orders(owner: Owner, honey: Store) -> None:
    empty = seen(owner, honey)
    assert empty["published"] is True and empty["currency"] is None
    assert empty["sales"] == empty["orders"] == {"now": 0, "before": 0}
    assert len(empty["by_day"]) == 7 and empty["best_sellers"] == empty["latest"] == []
    assert seen(owner, owner.add_store("Wax", online=False))["published"] is False


def test_wrong_values_and_other_people(
    app: FastAPI, client: TestClient, owner: Owner, honey: Store
) -> None:
    path = f"{honey.path}/overview"
    for query in ({}, {"zone": "Mars/Base"}, {"zone": "$NOW"}, {"zone": "../etc"},
                  {"zone": HOME, "days": 8}):  # fmt: skip
        answer = owner.client.get(path, params=query)
        assert answer.status_code == 422, query
    stranger = new_owner(app, client, "stranger@example.com")
    assert stranger.client.get(path, params={"zone": HOME}).status_code == 404
    assert client.get(path, params={"zone": HOME}).status_code == 401
    order(owner, honey, 1, datetime.now(UTC), (CANDLE, "Candle", 1, 1000))
    wax = stranger.add_store("Wax")
    theirs = stranger.client.get(f"{wax.path}/overview", params={"zone": HOME}).json()
    assert "Candle" not in str(theirs)
    # No name or email address of a shopper is in the answer.
    mine = owner.client.get(path, params={"zone": HOME}).text
    assert "Asha" not in mine and "asha@" not in mine


def paid_order(owner: Owner, store: Store, number: int, at: datetime, total: int,
               step: str = "to_deliver", paid: bool = True) -> None:  # fmt: skip
    order(owner, store, number, at, (CANDLE, "Candle", 1, total - 100))
    state = {"delivered": "done", "canceled": "canceled"}.get(step, "new")
    payment = {"kind": "mobile", "service": "EVC Plus", "number": "061 234", "name": "Asha"}
    if paid:
        payment |= {"confirmed_at": at, "arrived_minor": total}
    fields = {
        "is_test": False, "step": step, "state": state, "total_minor": total,
        "steps": [{"step": step, "at": at, "by": "owner", "note": ""}],
        "delivery": {"kind": "area", "name": "Hodan", "price_minor": 100, "time": ""},
        "payment": payment, "goods_minor": total - 100,
    }  # fmt: skip

    async def change() -> None:
        query = {"store_id": store.id, "number": number}
        await owner.db["orders"].update_one(query, {"$set": fields})

    owner.call(change)


def test_only_paid_real_orders_are_sales(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, NOW - timedelta(days=2), (WAX, "Wax", 1, 9_000))  # a test
    first = seen(owner, honey)
    assert first["tests"] is True and first["sales"]["now"] == 9_000
    assert first["attention"]["new_orders"] == 1 and first["attention"]["waiting"] is None
    # The first real order, even an unpaid one, ends the time of tests.
    paid_order(owner, honey, 2, NOW, 500, step="to_pay", paid=False)
    now = seen(owner, honey)
    assert now["tests"] is False and now["sales"]["now"] == now["orders"]["now"] == 0
    assert [one["number"] for one in now["latest"]] == [2]
    paid_order(owner, honey, 3, NOW, 700, step="to_check", paid=False)
    paid_order(owner, honey, 4, NOW, 1_100)
    paid_order(owner, honey, 5, NOW, 2_100, step="delivered")
    paid_order(owner, honey, 6, NOW, 4_100, step="canceled")  # paid, and canceled
    paid_order(owner, honey, 7, NOW, 8_100, step="on_the_way", paid=False)  # cash, not here yet
    paid_order(owner, honey, 8, NOW - timedelta(days=9), 300, step="delivered")
    now = seen(owner, honey)
    assert now["sales"] == {"now": 1_100 + 2_100, "before": 300}
    assert now["orders"] == {"now": 2, "before": 1}
    assert [(one["name"], one["pieces"], one["sales"]) for one in now["best_sellers"]] == [
        ("Candle", 2, 1_000 + 2_000)
    ]
    assert now["attention"]["new_orders"] == 0
    assert now["attention"]["waiting"] == {
        "to_check": 1, "to_deliver": 1, "under_way": 1, "to_return": 0, "to_pay": 1,
        "delivered": 2, "canceled": 1, "late": 0,
        "requests": 0, "slow_requests": 0,
    }  # fmt: skip
