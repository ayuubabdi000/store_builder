"""What owners and helpers read about credits, and the price that is sent along (008, US1)."""

# ruff: noqa: F401 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import CreditData
from store_builder.credits.prices import FIRST
from store_builder.credits.purses import Ledger
from tests.crediting import begin, end, give_plan, switch_on
from tests.fakes.coding_model import FakeModel
from tests.filled import Owner, new_owner
from tests.integration.test_helpers import join
from tests.shop import API, Shop

MINE = f"{API}/account/credits"


@pytest.fixture(autouse=True)
def limits(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits = "on"
    yield
    app.state.settings.owner_limits = "off"


@pytest.fixture
def account(shop: Shop) -> UUID:
    """The owner of `shop`, with 300 credits."""

    async def go() -> UUID:
        user = await shop.db["users"].find_one({})
        await switch_on(shop.db)
        await give_plan(shop.db, user["_id"])
        found: UUID = user["_id"]
        return found

    found: UUID = shop.call(go)
    return found


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def start(shop: Shop, price: str | None = None, **body: Any) -> Any:
    headers = {} if price is None else {"X-Credits": price}
    return shop.client.post(
        f"{shop.path}/jobs", json={"kind": "create_store", **body}, headers=headers
    )


def remove_one(key: str, book: Ledger) -> None:
    book.remove(1, key, why="Test")


def mine(shop: Shop, before: int | None = None) -> dict:
    answer = shop.client.get(MINE, params={"before": before} if before else {})
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_the_price_that_was_on_the_button(shop: Shop, account: UUID) -> None:
    shop.submit()
    for wrong in (None, "14", "x", "-15", "15.0", ""):
        answer = start(shop, wrong)
        assert answer.status_code == 409 and code(answer) == "price_changed", wrong
    assert mine(shop)["left"] == 300
    assert start(shop, "15").status_code == 202
    assert mine(shop)["left"] == 285


def test_all_prices(shop: Shop, account: UUID) -> None:
    found = shop.client.get(f"{shop.path}/prices").json()
    assert found == {"on": True, "prices": {**found["prices"], **FIRST}, "left": 300, "runs": True}
    assert found["prices"]["update_store"] == 0


def test_before_the_day(shop: Shop) -> None:
    assert shop.client.get(f"{shop.path}/prices").json() == {
        "on": False, "prices": {}, "left": None, "runs": True,
    }  # fmt: skip
    seen = mine(shop)
    assert (seen["on"], seen["left"], seen["changes"]) == (False, 0, [])
    shop.submit()
    assert start(shop).status_code == 202
    assert "ai" in shop.client.get(f"{API}/account").json()["use"]


def test_the_operator_is_not_limited(app: FastAPI, shop: Shop, account: UUID) -> None:
    settings = app.state.settings
    before, settings.operator_account = settings.operator_account, "OWNER@example.com"

    try:
        assert shop.client.get(f"{shop.path}/prices").json()["on"] is False
        shop.submit()
        assert start(shop).status_code == 202
    finally:
        settings.operator_account = before


def test_a_failure_says_that_they_are_back(shop: Shop, account: UUID) -> None:
    shop.submit()
    assert start(shop, "15").status_code == 202
    shop.usage_limit = 10
    job = shop.work(FakeModel())
    assert job["status"] == "failed" and "Your credits are back." in job["error"]["next_action"]
    seen = mine(shop)
    assert seen["left"] == 300
    back, held, month = seen["changes"]
    assert (back["what"], back["amount"], back["after"]) == ("back", 15, 300)
    assert (held["what"], held["amount"], held["after"]) == ("held", -15, 285)
    assert held["store"] == "Shop" and held["work"] == "create_store" and held["by"] == "you"
    assert held["state"] == "back" and month["what"] == "month"


def test_the_whole_list(shop: Shop, account: UUID) -> None:
    async def go() -> None:
        workspace = await shop.db["stores"].find_one({})
        same = {"store_id": workspace["_id"], "kind": "create_image", "agreed": 1}
        for how, used in (("succeeded", {"images": 1}), ("cancelled", {})):
            store, job = await begin(shop.db, account, **same)
            await end(shop.db, store, job, how, used)
        store, job = await begin(shop.db, account, **same, by=uuid4())
        await begin(shop.db, account)  # in a store that is gone

    shop.call(go)
    seen = mine(shop)
    gone, helper, _, cancelled, done, _ = seen["changes"]
    assert (gone["store"], gone["state"]) == (None, "held")
    assert (helper["by"], helper["state"]) == ("helper", "held")
    assert (cancelled["state"], done["state"]) == ("back", "charged")
    assert seen["month"]["left"] == seen["left"] == 300 - 1 - 1 - 12
    # Neither a number of somebody else, nor anything about costs.
    assert "job_id" not in str(seen) and "cost" not in str(seen)


def test_older_changes(shop: Shop, account: UUID) -> None:
    async def many() -> None:
        now, data = datetime.now(UTC), CreditData(shop.db)
        for number in range(120):
            key = f"g:{number}"
            await data.change(account, now, key, partial(remove_one, key))

    shop.call(many)
    first = mine(shop)
    assert len(first["changes"]) == 100 and first["more"]
    second = mine(shop, first["changes"][-1]["turn"])
    assert len(second["changes"]) == 21 and not second["more"]
    assert second["changes"][0]["turn"] == first["changes"][-1]["turn"] - 1


def test_what_waits_and_what_comes(shop: Shop, account: UUID) -> None:
    now = datetime.now(UTC)

    async def go() -> None:
        until = now + timedelta(days=300)
        data = CreditData(shop.db)
        await data.change(account, now, "b", lambda book: book.add("bought", 500, until, "b"))
        begins = now + timedelta(days=30)
        month = {"account_id": account, "amount": 300, "begins": begins, "opened": False}
        ends = begins + timedelta(days=30)
        await shop.db["credit_months"].insert_one({"_id": "x:1", **month, "ends": ends})

    shop.call(go)
    seen = mine(shop)
    assert seen["runs"] and seen["left"] == 800 and seen["next"]["amount"] == 300
    assert [(one["kind"], one["left"]) for one in seen["others"]] == [("bought", 500)]

    async def over() -> None:
        change = {"$set": {"plan.paid_until": now - timedelta(days=1)}}
        await shop.db["users"].update_one({"_id": account}, change)

    shop.call(over)
    assert mine(shop)["runs"] is False
    shop.submit()
    assert code(start(shop, "15")) == "no_plan"


@pytest.mark.parametrize(("rest", "note"), [(61, None), (60, None), (59, 59), (0, 0)])
def test_the_note_when_few_are_left(shop: Shop, account: UUID, rest: int, note: int | None) -> None:
    """Below 20 percent of a month."""

    async def spend() -> None:
        now = datetime.now(UTC)
        act = lambda book: book.remove(300 - rest, "x", why="Test")  # noqa: E731
        await CreditData(shop.db).change(account, now, "x", act)

    shop.call(spend)
    found = shop.client.get(f"{API}/notes").json()
    assert found["credits"] == (None if note is None else {"left": note})
    assert found["near"] == []


def test_the_old_limits_are_not_shown_any_more(shop: Shop, account: UUID) -> None:
    assert set(shop.client.get(f"{API}/account").json()["use"]) == {"stores", "online"}


def test_helpers_get_prices_and_nothing_else(app: FastAPI, shop: Shop, account: UUID) -> None:
    helper = join(app, shop, products=True)
    found = helper.get(f"{shop.path}/prices").json()
    assert found["on"] and found["left"] is None and found["prices"]["create_image"] == 1
    # Their own list is their own, and empty.
    seen = helper.get(MINE).json()
    assert seen["left"] == 0 and seen["changes"] == []
    only_orders = join(app, shop, "other@example.com", orders=True)
    assert only_orders.get(f"{shop.path}/prices").status_code == 403


def test_others_see_nothing(app: FastAPI, client: TestClient, shop: Shop, account: UUID) -> None:
    other = new_owner(app, client, "other@example.com")
    assert other.client.get(f"{shop.path}/prices").status_code == 404
    assert other.client.get(MINE).json()["changes"] == []
