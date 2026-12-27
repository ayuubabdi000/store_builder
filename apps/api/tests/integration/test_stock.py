"""Counting pieces: never sold twice, and exactly given back (FR-213 to FR-217)."""

# ruff: noqa: F401, F811 (the fixtures come from the tests of orders)

import io
import json
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import StoreData
from store_builder.sandbox.proxy import read_catalog
from tests.filled import new_owner
from tests.integration.test_orders import (
    Shopper,
    edit,
    gateway,
    products,
    shopper,
    store,
    with_sizes,
)
from tests.shop import API, Shop

ZONE = "?zone=Africa/Mogadishu"


def listed(shop: Shop) -> dict[str, list[tuple[str, int | None, str]]]:
    answer = shop.client.get(f"{shop.path}/stock")
    assert answer.status_code == 200, answer.text
    return {
        one["name"]: [(line["label"], line["quantity"], line["level"]) for line in one["lines"]]
        for one in answer.json()["products"]
    }


def write(shop: Shop, product: dict, quantity: Any, seen: Any = None, variant: Any = None) -> Any:
    body = {"product_id": product["id"], "variant_id": variant, "quantity": quantity, "seen": seen}
    return shop.client.put(f"{shop.path}/stock", json=body)


def left(shop: Shop, product: dict, variant: str | None = None) -> int | None:
    found = shop.records("stock", {"product_id": UUID(product["id"])})
    return next(
        (o["quantity"] for o in found if str(o["variant_id"] or "") == (variant or "")), None
    )


def cancel(shop: Shop, number: int) -> Any:
    return shop.post(f"orders/{number}/state", {"state": "canceled", "revision": 1})


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def slug(shop: Shop, product: dict) -> str:
    [record] = shop.records("products", {"_id": UUID(product["id"])})
    return str(record["slug"])


def seen_by_shoppers(shop: Shop, client: TestClient, product: dict) -> dict:
    [record] = shop.records("stores")
    path = f"/storefront/v1/stores/{record['public_id']}/products"
    all_ = client.get(path).json()
    one = client.get(f"{path}/{slug(shop, product)}").json()
    assert next(p for p in all_ if p["id"] == product["id"]) == one
    return one


def test_writing_a_number(shop: Shop, products: list[dict]) -> None:
    first = products[0]
    assert listed(shop)[first["name"]] == [("", None, "not_counted")]
    for quantity, level in ((10, "enough"), (4, "enough"), (3, "low"), (1, "low"), (0, "sold_out")):
        seen = left(shop, first)
        assert write(shop, first, quantity, seen).status_code == 200
        assert listed(shop)[first["name"]] == [("", quantity, level)]
    assert write(shop, first, None, 0).status_code == 200  # not counted any more
    assert listed(shop)[first["name"]] == [("", None, "not_counted")] and left(shop, first) is None
    for wrong in (-1, 100_000, 1.5, "many"):
        assert write(shop, first, wrong).status_code == 422
    assert write(shop, {"id": str(uuid4())}, 5).status_code == 404
    assert write(shop, first, 5, variant=str(uuid4())).status_code == 404
    history = shop.records("events", {"type": "stock.changed"})
    assert [(e["details"]["before"], e["details"]["after"]) for e in history][:2] == [
        (None, 10), (10, 4),
    ]  # fmt: skip


def test_the_number_changed_meanwhile(shop: Shop, products: list[dict]) -> None:
    first = products[0]
    write(shop, first, 5)
    for quantity, seen in ((9, 4), (9, None), (None, 4)):
        late = write(shop, first, quantity, seen)
        assert late.status_code == 409 and code(late) == "stock_changed"
    assert left(shop, first) == 5


def test_an_order_takes_and_canceling_returns(
    shop: Shop,
    client: TestClient,
    shopper: Shopper,
    products: list[dict],
) -> None:
    first, second = products[:2]
    write(shop, first, 2)
    assert seen_by_shoppers(shop, client, first)["availability"] == "available"
    shopper.put(first, 2)
    shopper.put(second, 3)  # this one is not counted
    assert shopper.order().status_code == 201
    assert left(shop, first) == 0 and left(shop, second) is None
    [order] = shop.records("orders")
    assert [(o["product_id"], o["quantity"]) for o in order["stock_taken"]] == [
        (UUID(first["id"]), 2)
    ]
    # At once, and without publishing again.
    assert seen_by_shoppers(shop, client, first)["availability"] == "unavailable"
    assert shopper.put(first).status_code == 409
    assert cancel(shop, 1).status_code == 200
    assert left(shop, first) == 2 and cancel(shop, 1).status_code == 409 and left(shop, first) == 2
    assert seen_by_shoppers(shop, client, first)["availability"] == "available"


def test_done_takes_and_returns_nothing(
    shop: Shop,
    shopper: Shopper,
    products: list[dict],
) -> None:
    write(shop, products[0], 5)
    shopper.put(products[0], 2)
    shopper.order()
    for revision, state in enumerate(("done", "new"), 1):
        body = {"state": state, "revision": revision}
        assert shop.post("orders/1/state", body).status_code == 200
        assert left(shop, products[0]) == 3


def test_twenty_shoppers_and_five_pieces(
    shop: Shop,
    gateway: TestClient,
    products: list[dict],
) -> None:
    first = products[0]
    write(shop, first, 5)
    shoppers = [Shopper(gateway, "bee") for _ in range(20)]
    for one in shoppers:
        assert one.put(first).status_code == 200
    checks = [one.get()["price_check"] for one in shoppers]
    with ThreadPoolExecutor(20) as pool:
        answers = list(
            pool.map(
                lambda pair: pair[0].order(price_check=pair[1]), zip(shoppers, checks, strict=True)
            )
        )
    assert Counter(a.status_code for a in answers) == {201: 5, 409: 15}, [a.text for a in answers]
    assert {code(a) for a in answers if a.status_code == 409} == {"not_available"}
    assert left(shop, first) == 0 and len(shop.records("orders")) == 5


def test_different_wishes_at_once(
    shop: Shop,
    gateway: TestClient,
    products: list[dict],
) -> None:
    """Whoever gets something gets all of it. What is left and what is sold is the beginning."""
    first, second = products[:2]
    write(shop, first, 7)
    write(shop, second, 4)
    shoppers = [Shopper(gateway, "bee") for _ in range(8)]
    for at, one in enumerate(shoppers):
        one.put(first, 1 + at % 3)
        one.put(second, 1 + at % 2)
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda one: one.order(), shoppers))
    assert {a.status_code for a in answers} <= {201, 409}
    sold: Counter[UUID] = Counter()
    for order in shop.records("orders"):
        assert len(order["items"]) == 2
        for item in order["items"]:
            sold[item["product_id"]] += item["quantity"]
    for product, begin in ((first, 7), (second, 4)):
        now = left(shop, product)
        assert now is not None and now >= 0 and now + sold[UUID(product["id"])] == begin


def test_asking_for_more_than_there_are(
    shop: Shop,
    client: TestClient,
    shopper: Shopper,
    products: list[dict],
) -> None:
    first = products[0]
    write(shop, first, 2)
    refused = shopper.put(first, 3)
    assert refused.status_code == 409 and refused.json()["error"]["message"] == "Only 2 left."
    assert shopper.put(first, 2).status_code == 200
    assert shopper.put(first, 1, add=True).status_code == 409  # three in all
    assert shopper.get()["count"] == 2
    # The owner lowers the number while the cart is full.
    write(shop, first, 1, 2)
    cart = shopper.get()
    assert cart["items"][0]["available"] is False and cart["can_order"] is False
    late = shopper.order()
    assert late.status_code == 409 and f"Only 1 left of {first['name']}." in late.text
    assert shop.records("orders") == [] and left(shop, first) == 1
    # The cart says how many there are, because the shopper wants more (FR-442).
    assert [line.pop("left") for line in cart["items"]] == [1]
    # Nowhere else does a shopper find a number.
    for text in (json.dumps(cart), json.dumps(seen_by_shoppers(shop, client, first))):
        assert not any(word in text for word in ("stock", "pieces", "left"))


def test_each_size_has_its_own_number(
    shop: Shop,
    client: TestClient,
    shopper: Shopper,
    products: list[dict],
) -> None:
    shirt = products[0]
    write(shop, shirt, 9)
    sizes = with_sizes(shop, shirt)
    # New sizes are not counted, and the old number of the whole product no longer matters.
    assert listed(shop)[shirt["name"]] == [
        ("Small", None, "not_counted"), ("Large", None, "not_counted"),
    ]  # fmt: skip
    assert write(shop, shirt, 5).status_code == 404  # a size is needed
    assert write(shop, shirt, 1, variant=sizes["Small"]).status_code == 200
    assert left(shop, shirt) is None  # the old number is gone
    shopper.put(shirt, 1, sizes["Small"])
    assert shopper.order().status_code == 201
    seen = seen_by_shoppers(shop, client, shirt)
    offered = {v["choices"]["Size"]: v["availability"] for v in seen["variants"]}
    assert offered == {"Small": "unavailable", "Large": "available"}
    assert seen["availability"] == "available"  # one version is enough
    assert shopper.put(shirt, 1, sizes["Small"]).status_code == 409
    assert shopper.put(shirt, 1, sizes["Large"]).status_code == 200
    assert cancel(shop, 1).status_code == 200 and left(shop, shirt, sizes["Small"]) == 1


def test_canceling_when_the_count_or_product_is_gone(
    shop: Shop,
    shopper: Shopper,
    products: list[dict],
) -> None:
    first, second = products[:2]
    shopper.put(first)
    shopper.order()  # from before this product was counted
    write(shop, first, 5)
    assert cancel(shop, 1).status_code == 200 and left(shop, first) == 5
    shopper.put(first)
    shopper.order()
    write(shop, first, None, 4)
    assert cancel(shop, 2).status_code == 200 and left(shop, first) is None
    write(shop, second, 5)
    shopper.put(second)
    shopper.order()
    shop.client.delete(f"{shop.path}/products/{second['id']}")
    assert cancel(shop, 3).status_code == 200
    write(shop, first, 1)  # the next change tidies up
    assert left(shop, second) is None and left(shop, first) == 1


def test_a_preview_shows_the_same(shop: Shop, products: list[dict]) -> None:
    write(shop, products[0], 0)
    [record] = shop.records("stores")
    path = f"/storefront/v1/stores/{record['public_id']}/products/{slug(shop, products[0])}"
    data = StoreData(shop.db, record["_id"])
    status, _, body = shop.call(read_catalog, data, record["public_id"], "GET", path)
    assert status == 200 and json.loads(body)["availability"] == "unavailable"


def test_what_needs_the_owner(shop: Shop, products: list[dict]) -> None:
    def step() -> tuple[str, int | None]:
        steps = shop.client.get(f"{shop.path}/steps").json()["steps"]
        return next((one["state"], one["count"]) for one in steps if one["id"] == "stock")

    def attention() -> tuple[int, int]:
        found = shop.client.get(f"{shop.path}/overview{ZONE}").json()["attention"]
        return found["sold_out"], found["almost_sold_out"]

    assert step() == ("open", None) and attention() == (0, 0)
    write(shop, products[0], 0)
    write(shop, products[1], 2)
    write(shop, products[2], 50)
    assert step() == ("waiting", 1) and attention() == (1, 1)
    write(shop, products[0], 9, 0)
    assert step() == ("open", None) and attention() == (0, 1)


def test_the_owners_download_and_other_people(
    app: FastAPI,
    client: TestClient,
    shop: Shop,
    products: list[dict],
) -> None:
    write(shop, products[0], 7)
    body = {"password": "a long test password"}
    file = shop.client.post(f"{API}/account/download", json=body)
    with zipfile.ZipFile(io.BytesIO(file.content)) as packed:
        data = json.loads(packed.read("data.json"))
    found = {one["name"]: one["pieces"] for one in data["stores"][0]["products"]}
    assert found[products[0]["name"]] == [{"version": "", "pieces": 7}]
    assert found[products[1]["name"]] == []

    stranger = new_owner(app, client, "stranger@example.com")
    nobody = TestClient(app, headers=dict(client.headers))
    nobody.portal = client.portal
    number = {"product_id": products[0]["id"], "quantity": 1, "seen": 7}
    for who, status in ((stranger.client, 404), (nobody, 401)):
        assert who.get(f"{shop.path}/stock").status_code == status
        assert who.put(f"{shop.path}/stock", json=number).status_code == status

    async def block() -> None:
        blocked = {"reason": "Only a test.", "at": datetime.now(UTC)}
        await shop.db["users"].update_one(
            {"email": "owner@example.com"}, {"$set": {"blocked": blocked}}
        )

    shop.call(block)
    refused = write(shop, products[0], 1, 7)
    assert refused.status_code == 403 and code(refused) == "blocked"
    assert listed(shop)[products[0]["name"]] == [("", 7, "enough")]  # looking is allowed


def test_the_cart_offers_what_is_left(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    [candle, soap, *_] = products
    assert write(shop, candle, 5).status_code == 200
    shopper.put(candle, 3)
    shopper.put(soap, 2)
    assert [line["left"] for line in shopper.get()["items"]] == [None, None]
    assert write(shop, candle, 2, seen=5).status_code == 200
    first, second = shopper.get()["items"]
    assert (first["available"], first["left"]) == (False, 2)
    assert (second["available"], second["left"]) == (True, None)  # never without a reason
    refused = shopper.order().json()["error"]
    assert "Only 2 left" in refused["message"] and refused["next_action"].startswith("Take fewer")
    shopper.put(candle, 2)
    assert [line["left"] for line in shopper.get()["items"]] == [None, None]
    assert shopper.order().status_code == 201
    # Nothing left is not "only 0 left".
    shopper.put(soap, 1)
    assert write(shop, soap, 0).status_code == 200
    assert [(line["available"], line["left"]) for line in shopper.get()["items"]] == [(False, None)]
