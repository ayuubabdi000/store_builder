"""An unpaid plan stops nobody from finishing orders, downloading, or leaving (006, FR-535)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import PlanData
from tests.integration.test_discounts import real
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_receipts import pay, step
from tests.real import order_now
from tests.shop import API, Shop

ZERO = dict.fromkeys(("stores", "online", "ai", "searches", "pictures"), 0)


def stop(shop: Shop) -> None:
    """The plan of the owner ended 15 days ago, and the timer has seen it."""
    [space] = shop.records("workspaces")
    until = datetime.now(UTC).replace(microsecond=0) - timedelta(days=15)

    async def end() -> None:
        plan = {
            "name": "Small", "limits": ZERO, "since": until - timedelta(days=30),
            "paid_until": until, "warned": [14, 7, 1, 0], "stopped": False,
        }  # fmt: skip
        await shop.db["users"].update_one({"_id": space["owner_id"]}, {"$set": {"plan": plan}})
        assert await PlanData(shop.db).stop(space["owner_id"], until, False)

    shop.call(end)


def test_the_open_order_goes_on(real: Shop, shopper: Shopper, products: list[dict]) -> None:
    place = order_now(real, shopper, products[0])
    stop(real)
    assert shopper.client.get("/-/order").status_code == 404  # nothing new can be ordered
    assert shopper.client.get(place).status_code == 200
    pay(real, 1)
    assert step(real, 1, "delivered").status_code == 200
    assert "elivered" in shopper.client.get(place).text


def test_taking_it_all_along_and_leaving(real: Shop, products: list[dict]) -> None:
    stop(real)
    account = f"{API}/account"
    assert real.client.get(f"{real.path}/orders").status_code == 200
    got = real.client.post(f"{account}/download", json={"password": "a long test password"})
    assert got.status_code == 200
    assert real.records("products") and real.records("stores")[0]["closed_for"] == ["unpaid"]
    left = real.client.post(f"{account}/deletion", json={"password": "a long test password"})
    assert left.status_code in (200, 202), left.text
