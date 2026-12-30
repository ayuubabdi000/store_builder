"""Carts and unpaid test orders at a store's own address (FR-037 to FR-041, AX-11)."""

import asyncio
import json
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pymongo.errors import WriteError

from store_builder.app import create_app
from store_builder.commerce import shop_api
from store_builder.commerce.retention import forget_old_shoppers
from store_builder.commerce.shop_api import COOKIE
from store_builder.core.database import RetentionData
from store_builder.deployments.gateway import create_shops
from store_builder.previews.gateway import create_gateway
from tests.conftest import ORIGIN
from tests.fakes.sandbox import FakeSandboxes, FakeStore, page
from tests.integration.test_storefront_api import approve
from tests.shop import Shop

BASE = "shops.localhost:8003"
WHO = {"name": "Asha Noor", "email": "Asha@example.com"}


class Shopper:
    """A browser at one store. It keeps its cookies."""

    def __init__(self, gateway: TestClient, name: str) -> None:
        # Browsers treat *.localhost as safe, and so keep a cookie that is meant for https.
        self.client = TestClient(gateway.app, base_url=f"https://{name}.{BASE}")
        self.client.portal = gateway.portal  # the program that runs already
        self.headers = {"Origin": f"http://{name}.{BASE}"}

    def get(self) -> dict:
        answer = self.client.get("/shop-api/cart")
        assert answer.status_code == 200, answer.text
        assert answer.headers["cache-control"] == "no-store"
        return answer.json()

    def put(self, product: dict, quantity: int = 1, variant: Any = None, **more: Any) -> Any:
        body = {"product_id": product["id"], "variant_id": variant, "quantity": quantity, **more}
        return self.client.put("/shop-api/cart/items", json=body, headers=self.headers)

    def remove(self, product: dict, variant: str | None = None) -> Any:
        which = {"product_id": product["id"], **({"variant_id": variant} if variant else {})}
        return self.client.delete("/shop-api/cart/items", params=which, headers=self.headers)

    def order(self, **changes: Any) -> Any:
        body = {**WHO, "price_check": self.get()["price_check"], **changes}
        return self.client.post("/shop-api/orders", json=body, headers=self.headers)


def publish(shop: Shop, name: str) -> list[dict]:
    """A store that shoppers can open, without building it. Returns its products."""
    shop.make_products()
    approve(shop)
    [workspace] = shop.records("workspaces", {"_id": UUID(shop.path.rsplit("/", 1)[1])})

    async def open_it() -> None:
        fields = {"public_name": name, "public_access": True, "status": "live"}
        await shop.db["stores"].update_one({"workspace_id": workspace["_id"]}, {"$set": fields})

    shop.call(open_it)
    # The ones without sizes, which need no choice.
    return [p for p in shop.catalog()["products"] if not p["variants"]]


@pytest.fixture
def store() -> FakeStore:
    return FakeStore(lambda _: page("A page"))


@pytest.fixture
def gateway(app: FastAPI, store: FakeStore) -> Iterator[TestClient]:
    with TestClient(create_shops(app.state.settings, store, pause=60)) as running:
        yield running


@pytest.fixture
def products(shop: Shop) -> list[dict]:
    return publish(shop, "bee")


@pytest.fixture
def shopper(gateway: TestClient, products: list[dict]) -> Shopper:
    return Shopper(gateway, "bee")


def agreeing(send: Any, body: dict[str, Any]) -> Any:
    """An owner who reads what they would lose, and wants it all the same (011, FR-1010)."""
    answer = send(body)
    if answer.status_code != 409 or answer.json()["error"]["code"] != "below_cost":
        return answer
    lost = sum(one["lost_minor"] for one in answer.json()["error"]["losses"])
    return send({**body, "loss_agreed": lost})


def edit(shop: Shop, product: dict, **changes: Any) -> dict:
    fields = (
        "name",
        "description",
        "category",
        "price_minor",
        "availability",
        "attributes",
        "options",
        "variants",
    )
    now = next(p for p in shop.catalog()["products"] if p["id"] == product["id"])
    body = {**{key: now[key] for key in fields}, "revision": now["revision"], **changes}
    path = f"{shop.path}/products/{product['id']}"
    saved = agreeing(lambda one: shop.client.patch(path, json=one), body)
    assert saved.status_code == 200, saved.text
    return saved.json()


def with_sizes(shop: Shop, product: dict) -> dict[str, str]:
    """Gives a product a small and a large size, and returns their IDs."""
    edit(
        shop,
        product,
        options=[{"name": "Size", "values": ["Small", "Large"]}],
        variants=[
            {"choices": {"Size": "Small"}, "price_minor": 1000, "availability": "available"},
            {"choices": {"Size": "Large"}, "price_minor": 1500, "availability": "available"},
        ],
    )
    [record] = shop.records("products", {"_id": UUID(product["id"])})
    return {v["choices"]["Size"]: str(v["id"]) for v in record["variants"]}


def owner_sees(shop: Shop) -> dict:
    return shop.client.get(f"{shop.path}/orders").json()


def test_quantities_and_totals(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    first, second = products[:2]
    assert shopper.get() == {
        "items": [],
        "count": 0,
        "currency": "",
        "goods_minor": 0,
        "discount_minor": 0,
        "total_minor": 0,
        "code": None,
        "code_trouble": None,
        "code_missing_minor": None,
        "can_order": False,
        "price_check": "empty",
        "delivery_from_minor": None,
        "delivery_to_minor": None,
        "collect": False,
    }
    added = shopper.put(first, 2)
    assert added.status_code == 200, added.text
    [line] = added.json()["items"]
    assert (line["name"], line["quantity"]) == (first["name"], 2)
    assert line["line_total_minor"] == added.json()["total_minor"] == 2 * first["price_minor"]
    shopper.put(first, 1, add=True)
    both = shopper.put(second).json()
    assert [i["quantity"] for i in both["items"]] == [3, 1] and both["count"] == 4
    assert both["total_minor"] == 3 * first["price_minor"] + second["price_minor"]
    assert shopper.put(first, 5).json()["items"][0]["quantity"] == 5
    assert shopper.put(first, 20, add=True).json()["items"][0]["quantity"] == 20
    left = shopper.remove(first).json()
    assert left["total_minor"] == second["price_minor"] and left == shopper.get()
    assert shopper.remove(second).json()["items"] == []
    for wrong in (0, 21, -1, 1.5, "many"):
        assert shopper.put(first, wrong).status_code == 422  # type: ignore[arg-type]
    # Nothing about money, and no readable key, is kept in a cart.
    shopper.put(first)
    [cart] = shop.records("carts")
    assert "price" not in str(cart) and shopper.client.cookies[COOKIE] not in str(cart)


def test_the_cookie_cannot_be_read_by_a_page(shopper: Shopper, products: list[dict]) -> None:
    cookie = shopper.put(products[0]).headers["set-cookie"]
    for part in (f"{COOKIE}=", "HttpOnly", "Secure", "SameSite=strict", "Path=/"):
        assert part in cookie
    assert "Domain" not in cookie


def test_each_size_has_its_own_line_and_price(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    shirt = products[0]
    sizes = with_sizes(shop, shirt)
    assert shopper.put(shirt).status_code == 409  # a size must be chosen
    assert shopper.put(shirt, variant=str(uuid4())).status_code == 409
    assert shopper.put(products[1], variant=sizes["Small"]).status_code == 409
    shopper.put(shirt, 1, sizes["Small"])
    cart = shopper.put(shirt, 2, sizes["Large"]).json()
    assert [(i["label"], i["line_total_minor"]) for i in cart["items"]] == [
        ("Small", 1000),
        ("Large", 3000),
    ]
    assert shopper.remove(shirt, sizes["Small"]).json()["total_minor"] == 3000
    assert shopper.order().status_code == 201
    [order] = owner_sees(shop)["orders"]
    assert order["items"][0]["variant_label"] == "Large"


def test_an_order_is_an_unpaid_test_with_our_own_total(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    first = products[0]
    shopper.put(first, 2, price_minor=1, unit_price_minor=1)
    placed = shopper.order(
        total_minor=1, items=[{"product_id": first["id"], "unit_price_minor": 1}], is_test=False
    )
    assert placed.status_code == 201, placed.text
    order = placed.json()
    assert order["is_test"] is True and order["number"] == 1
    assert order["total_minor"] == 2 * first["price_minor"]
    assert "asha" not in placed.text.lower()  # the confirmation repeats no personal details
    [saved] = shop.records("orders")
    assert saved["is_test"] is True and saved["total_minor"] == 2 * first["price_minor"]
    assert not any(word in str(saved).lower() for word in ("card", "payment", "address"))
    assert shopper.get()["items"] == []  # the cart was used

    # A later change of the product does not change the order.
    edit(shop, first, name="Another name", price_minor=9_999)
    [listed] = owner_sees(shop)["orders"]
    assert listed["items"][0]["product_name"] == first["name"]
    assert listed["total_minor"] == 2 * first["price_minor"]
    assert (listed["customer_name"], listed["customer_email"]) == ("Asha Noor", "asha@example.com")

    # The next order gets the next number.
    shopper.put(first)
    assert shopper.order().json()["number"] == 2
    assert [o["number"] for o in owner_sees(shop)["orders"]] == [2, 1]
    assert owner_sees(shop)["total"] == 2


def test_a_double_click_makes_one_order(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    shopper.put(products[0], 2)
    body = {**WHO, "price_check": shopper.get()["price_check"]}

    def click(_: int) -> Any:
        return shopper.client.post("/shop-api/orders", json=body, headers=shopper.headers)

    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(click, range(6)))
    assert {a.status_code for a in answers} == {201}
    assert len({a.text for a in answers}) == 1
    assert click(0).json() == answers[0].json()  # a retry much later, too
    assert len(shop.records("orders")) == 1


def test_many_shoppers_at_once_get_different_numbers(
    shop: Shop, gateway: TestClient, products: list[dict]
) -> None:
    shoppers = [Shopper(gateway, "bee") for _ in range(4)]
    for one in shoppers:
        assert one.put(products[0]).status_code == 200
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda one: one.order(), shoppers))
    assert sorted(a.json()["number"] for a in answers) == [1, 2, 3, 4]


def test_two_changes_at_once_are_both_kept(shopper: Shopper, products: list[dict]) -> None:
    shopper.put(products[0])
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda p: shopper.put(p, 2), products[1:5]))
    assert [a.status_code for a in answers] == [200] * len(products[1:5]), answers[0].text
    assert len(shopper.get()["items"]) == 1 + len(products[1:5]) >= 4


def test_a_changed_price_is_shown_before_ordering(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    first = products[0]
    shopper.put(first)
    seen = shopper.get()["price_check"]
    edit(shop, first, price_minor=first["price_minor"] + 500)
    refused = shopper.order(price_check=seen)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "cart_changed"
    assert shop.records("orders") == []
    now = shopper.get()
    assert now["total_minor"] == first["price_minor"] + 500 and now["price_check"] != seen
    assert shopper.order().json()["total_minor"] == first["price_minor"] + 500


@pytest.mark.parametrize("how", ["unavailable", "removed", "sizes"])
def test_what_is_gone_cannot_be_ordered(
    shop: Shop, shopper: Shopper, products: list[dict], how: str
) -> None:
    first, second = products[:2]
    shopper.put(first)
    shopper.put(second)
    if how == "unavailable":
        edit(shop, first, availability="unavailable")
    elif how == "removed":
        shop.client.delete(f"{shop.path}/products/{first['id']}")
    else:
        with_sizes(shop, first)
    cart = shopper.get()
    assert [i["available"] for i in cart["items"]] == [False, True]
    assert cart["total_minor"] == second["price_minor"] and not cart["can_order"]
    refused = shopper.order()
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "not_available"
    assert first["name"] in refused.json()["error"]["message"]
    assert shopper.put(first).status_code == 409
    shopper.remove(first)
    assert shopper.order().status_code == 201


@pytest.mark.parametrize(
    "wrong",
    [{"name": " "}, {"name": "x" * 81}, {"email": "no"}, {"email": None}, {"name": None}],
)
def test_details_are_checked_and_never_repeated(
    shop: Shop, shopper: Shopper, products: list[dict], wrong: dict
) -> None:
    shopper.put(products[0])
    refused = shopper.order(**wrong)
    assert refused.status_code == 422 and list(refused.json()["error"]["fields"]) == list(wrong)
    assert "xxxx" not in refused.text and shop.records("orders") == []


def test_an_empty_cart_cannot_be_ordered(shopper: Shopper) -> None:
    refused = shopper.order()
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "cart_empty"


def test_stores_never_see_each_others_orders(
    app: FastAPI, shop: Shop, gateway: TestClient, shopper: Shopper, products: list[dict],
    checkpoints: Any,
) -> None:  # fmt: skip
    second = create_app(app.state.settings)
    with TestClient(second, headers={"Origin": ORIGIN}) as client:
        other = Shop(second, client, checkpoints, "other@example.com")
        theirs = publish(other, "wax")
        shopper.put(products[0])
        elsewhere = Shopper(gateway, "wax")
        # A cart's key opens nothing in another store, and neither does another store's product.
        elsewhere.client.cookies.set(COOKIE, shopper.client.cookies[COOKIE])
        assert elsewhere.get()["items"] == []
        assert elsewhere.put(products[0]).status_code == 409
        assert shopper.order().status_code == 201
        assert elsewhere.client.post(
            "/shop-api/orders", json={**WHO, "price_check": "x"}, headers=elsewhere.headers
        ).json()["error"]["code"] == "cart_empty"  # fmt: skip
        assert owner_sees(shop)["total"] == 1 and owner_sees(other) == {
        "counts": {"new": 0, "done": 0, "canceled": 0}, "waiting": None, "total": 0, "orders": [],
    }  # fmt: skip
        assert client.get(f"{shop.path}/orders").status_code == 404
        # Each store counts for itself.
        fresh = Shopper(gateway, "wax")
        fresh.put(theirs[0])
        assert fresh.order().json()["number"] == 1
        assert len(owner_sees(other)["orders"]) == 1 == len(owner_sees(shop)["orders"])


def test_only_the_store_itself_may_ask(shopper: Shopper, products: list[dict]) -> None:
    shopper.put(products[0])
    for origin in ("https://evil.test", f"http://wax.{BASE}", "null", None):
        shopper.headers = {"Origin": origin} if origin else {}
        for refused in (shopper.put(products[0]), shopper.remove(products[0]), shopper.order()):
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "wrong_origin"
    assert shopper.get()["count"] == 1


def test_long_requests_and_too_many_are_refused(
    shopper: Shopper, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert shopper.put(products[0], junk="x" * 6_000).status_code == 413
    monkeypatch.setattr(shop_api, "MOST_ORDERS", 3)
    answers = [shopper.order().status_code for _ in range(4)]
    assert answers == [409, 409, 409, 429]


def test_one_visitor_cannot_stop_the_orders_of_others(
    shopper: Shopper, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shop_api, "MOST_ORDERS", 4)
    monkeypatch.setattr(shop_api, "MOST_ORDERS_OF_ONE", 2)

    def order(visitor: str) -> int:
        shopper.headers["X-Forwarded-For"] = visitor
        return shopper.order().status_code

    assert [order("8.8.8.8") for _ in range(9)] == [409] * 2 + [429] * 7
    # What was refused did not use up the store's own limit.
    assert [order("1.1.1.1") for _ in range(3)] == [409, 409, 429]
    assert order("9.9.9.9") == 429  # now it is the store that has had enough


def test_visitors_without_an_address_are_not_one_person(
    shopper: Shopper, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the web server names only itself, a limit for one would stop everybody."""
    monkeypatch.setattr(shop_api, "MOST_ORDERS_OF_ONE", 1)
    shopper.headers["X-Forwarded-For"] = "172.18.0.5"
    assert [shopper.order().status_code for _ in range(3)] == [409] * 3


def test_a_store_that_is_not_published_has_no_cart(
    shop: Shop, app: FastAPI, shopper: Shopper, products: list[dict]
) -> None:
    async def close() -> None:
        await shop.db["stores"].update_many({}, {"$set": {"public_access": False}})

    shop.call(close)
    assert shopper.client.get("/shop-api/cart").status_code == 404
    assert shopper.put(products[0]).status_code == 404
    with TestClient(create_gateway(app.state.settings, FakeSandboxes())) as preview:
        for method in ("GET", "PUT", "POST", "DELETE"):
            closed = preview.request(method, "/shop-api/cart")
            assert closed.status_code == 403 and closed.json()["error"]["code"] == "preview"


def test_the_stores_own_code_sees_nothing_of_a_shopper(
    shopper: Shopper, store: FakeStore, products: list[dict]
) -> None:
    shopper.put(products[0])
    assert shopper.order().status_code == 201
    assert "asha" not in json.dumps(store.sent).lower() and COOKIE not in json.dumps(store.sent)


def test_old_details_are_deleted_and_the_order_stays(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    for _ in range(2):
        shopper.put(products[0])
        shopper.order()

    async def make_old() -> None:
        old = {"$set": {"details_until": datetime.now(UTC) - timedelta(seconds=1)}}
        await shop.db["orders"].update_one({"number": 1}, old)

    shop.call(make_old)
    hidden = owner_sees(shop)["orders"][1]  # even before anything was deleted
    assert hidden["customer_name"] is None and hidden["total_minor"] > 0

    async def clean() -> None:
        cleaning = asyncio.create_task(forget_old_shoppers(RetentionData(shop.db), pause=0.01))
        async with asyncio.timeout(20):
            while await shop.db["orders"].find_one({"number": 1, "customer_name": {"$ne": None}}):  # noqa: ASYNC110
                await asyncio.sleep(0.02)
        await asyncio.sleep(0.1)  # time enough to delete too much, if it did
        cleaning.cancel()
        await asyncio.wait({cleaning})

    shop.call(clean)
    old, new = sorted(shop.records("orders"), key=lambda one: one["number"])
    assert old["customer_name"] is old["customer_email"] is old["details_until"] is None
    assert old["total_minor"] == products[0]["price_minor"] and new["customer_name"] == "Asha Noor"


def test_an_expired_cart_is_empty(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    shopper.put(products[0])

    async def expire() -> None:
        old = {"$set": {"expires_at": datetime.now(UTC) - timedelta(seconds=1)}}
        await shop.db["carts"].update_many({}, old)

    shop.call(expire)
    assert shopper.get()["items"] == []
    assert shopper.put(products[1]).json()["count"] == 1  # a new one starts


def test_the_owner_can_only_read(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    shopper.put(products[0])
    shopper.order()
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert shop.client.request(method, f"{shop.path}/orders", json={}).status_code == 405
    shop.client.cookies.clear()
    assert shop.client.get(f"{shop.path}/orders").status_code == 401


def test_the_database_refuses_a_paid_order(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    shopper.put(products[0])
    shopper.order()

    async def change(update: dict) -> None:
        await shop.db["orders"].update_one({}, {"$set": update})

    for update in ({"is_test": False}, {"card": "4242"}, {"total_minor": -1}):
        with pytest.raises(WriteError):
            shop.call(change, update)
