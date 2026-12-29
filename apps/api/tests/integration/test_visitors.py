"""The owner sees how many people came, and nobody can find out who (006, FR-518, FR-519)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient

from store_builder.core.database import HostedData
from tests.filled import everything
from tests.integration.test_operator import boss, owner, secret
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.shop import Shop

PHONE = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"
ADDRESS = "41.223.1.7"


def seen(shop: Shop, days: int = 7) -> dict:
    return shop.client.get(f"{shop.path}/visitors", params={"days": days}).json()


def save(gateway: TestClient, shop: Shop) -> None:
    async def now() -> None:
        await gateway.app.state.visitors.save(HostedData(shop.db))  # type: ignore[attr-defined]

    shop.call(now)


def as_phone(shopper: Shopper, address: str = ADDRESS) -> None:
    shopper.client.headers.update({"User-Agent": PHONE, "X-Forwarded-For": address})


def test_carts_and_orders_count(
    shop: Shop, gateway: TestClient, shopper: Shopper, products: list[dict]
) -> None:
    as_phone(shopper)
    shopper.put(products[0])
    shopper.put(products[1])
    assert shopper.order().status_code == 201
    other = Shopper(gateway, "bee")
    as_phone(other, "41.223.1.8")
    other.put(products[0])
    program = Shopper(gateway, "bee")
    program.client.headers.update({"User-Agent": "curl/8", "X-Forwarded-For": "41.223.1.9"})
    program.put(products[0])
    save(gateway, shop)
    save(gateway, shop)  # nothing is added twice
    found = seen(shop)
    assert [found[name] for name in ("visitors", "looked", "carts", "orders")] == [2, 0, 2, 1]
    assert len(found["by_day"]) == 7 and found["by_day"][-1]["visitors"] == 2
    kept = shop.call(everything, shop.db)
    for private in (ADDRESS, "41.223", "Android"):
        assert private not in kept


def test_opened_products_and_old_days(shop: Shop, products: list[dict]) -> None:
    today = datetime.now(UTC)
    slug = shop.records("products", {"name": products[0]["name"]})[0]["slug"]
    store_id = shop.records("stores")[0]["_id"]

    async def add() -> None:
        hosted = HostedData(shop.db)
        for back, count in ((0, 2), (5, 3), (20, 7), (80, 9)):
            day = f"{today - timedelta(days=back):%Y-%m-%d}"
            sums = {"visitors": count, "looked": 1, f"products.{slug}": 1, "products.gone": 9}
            await hosted.add_visits(store_id, day, sums)

    shop.call(add)
    assert [seen(shop, days)["visitors"] for days in (7, 30, 90)] == [5, 12, 21]
    assert seen(shop, 90)["opened"] == [{"name": products[0]["name"], "visitors": 4}]
    [record, *_] = shop.records("visit_days", {"visitors": 9})
    assert timedelta(days=9) < record["delete_at"].replace(tzinfo=UTC) - today < timedelta(days=12)


def test_only_the_owner(shop: Shop, owner: Any) -> None:
    assert owner.client.get(f"{shop.path}/visitors").status_code == 404
    assert shop.client.get(f"{shop.path}/visitors?days=8").status_code == 422
