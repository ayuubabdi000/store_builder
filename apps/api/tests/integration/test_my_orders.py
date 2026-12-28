"""Coming back without an account (Story 10, FR-449 to FR-452)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from store_builder.shopping.device import ORDERS
from store_builder.shopping.looks import TIMES
from store_builder.trust.line import line
from tests.integration.test_order_steps import done, go, reads, see
from tests.integration.test_orders import Shopper, edit, gateway, products, shopper, store
from tests.integration.test_real_orders import pieces
from tests.integration.test_requests import delivered
from tests.real import go_real, order_now, real_orders, send, show_version
from tests.shop import Shop

MINE = "/-/orders"


def test_the_orders_of_a_device(
    shop: Shop, shopper: Shopper, gateway: TestClient, products: list[dict]
) -> None:
    assert shopper.client.get(MINE).status_code == 404  # only tests here
    go_real(shop)
    assert "No order was placed on this device" in reads(shopper, MINE)
    first = order_now(shop, shopper, products[0], 2)
    second = order_now(shop, shopper, products[1])
    page = shopper.client.get(MINE)
    assert page.headers["cache-control"] == "no-store"
    assert page.headers["referrer-policy"] == "origin"
    assert page.text.index("Order 2") < page.text.index("Order 1")
    for words in (first, second, f"2 {TIMES} {products[0]['name']}", "Not paid yet"):
        assert words in page.text, words
    assert "Amina" not in page.text and "061" not in page.text
    # Another device sees nothing, and neither does a script of the store.
    assert "No order was placed" in reads(Shopper(gateway, "bee"), MINE)
    assert shopper.client.get(MINE, headers={"Sec-Fetch-Dest": "empty"}).status_code == 404
    # No script can read it, and what was changed or comes from elsewhere is left out.
    shopper.put(products[0])
    cookie = shopper.client.cookies[ORDERS]
    other = Shopper(gateway, "bee")
    other.client.cookies.set(ORDERS, f"{'A' * 43}.x..{cookie.split('.')[0][:-1]}B.{cookie[:43]}")
    assert reads(other, MINE).count("<h2>") == 1
    # The orders stay, only the list goes.
    gone = send(shopper, MINE, {"do": "forget"})
    assert gone.status_code == 303 and "No order was placed" in reads(shopper, MINE)
    assert len(real_orders(shop)) == 2 and shopper.client.get(first).status_code == 200


def test_the_cookie(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    from tests.integration.test_real_orders import agreed, details

    go_real(shop)
    shopper.put(products[0])
    given = details(shop)
    seal = agreed(send(shopper, "/-/order", {**given, "do": "check"}).text)
    placed = send(shopper, "/-/order", {**given, "agreed": seal, "do": "order"})
    [cookie] = [one for one in placed.headers.get_list("set-cookie") if ORDERS in one]
    for rule in ("HttpOnly", "Secure", "SameSite=strict", "Path=/", "Max-Age=15552000"):
        assert rule in cookie, rule
    assert cookie.startswith("__Host-") and "Domain" not in cookie


def test_a_long_list(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    for _ in range(22):
        order_now(shop, shopper, products[0])
    page = reads(shopper, MINE)
    assert page.count("<h2>") == 20 and "Order 22" in page and ">Order 2<" not in page


def test_ordering_again(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    first, second = products[:2]
    shopper.put(second)
    place = delivered(shop, shopper, first, 3)
    link = place.rpartition("/")[2]
    assert "Order again" in reads(shopper, place)
    edit(shop, first, price_minor=7_700)
    for _ in range(2):  # pressed twice
        again = send(shopper, MINE, {"do": "again", "order": link})
        assert (again.status_code, again.headers["location"]) == (303, "/cart")
    cart = shopper.get()
    assert {one["name"]: one["quantity"] for one in cart["items"]} == {
        first["name"]: 3,
        second["name"]: 1,
    }
    [price] = [o["unit_price_minor"] for o in cart["items"] if o["name"] == first["name"]]
    assert price == 7_700  # today's price
    assert len(real_orders(shop)) == 1  # nothing is ordered by this press alone
    # Fewer pieces than before, and one that is not sold any more.
    pieces(shop, first, 2)
    edit(shop, second, availability="unavailable")
    page = send(shopper, MINE, {"do": "again", "order": link})
    assert page.status_code == 200 and "Not everything is there" in page.text
    assert first["name"] in page.text and second["name"] in page.text
    [quantity] = [o["quantity"] for o in shopper.get()["items"] if o["name"] == first["name"]]
    assert quantity == 2
    for wrong in ("", "x", "A" * 43):
        assert send(shopper, MINE, {"do": "again", "order": wrong}).status_code == 404
    strange = {"Origin": "https://evil.example"}
    body = {"do": "again", "order": link}
    assert send(shopper, MINE, body, headers=strange).status_code == 403
    # A store that sells nothing now offers it nowhere, but shows the orders.
    shop.client.delete(f"{shop.path}/selling/real")
    assert "Order again" not in reads(shopper, MINE) and "Order 1" in reads(shopper, MINE)
    assert send(shopper, MINE, body).status_code == 404


def test_how_was_it(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    say = {"do": "answer", "good": "no", "text": "The candle smells <b>odd</b>."}
    assert send(shopper, place, say).status_code == 422
    done(go(shop, "to_deliver"))
    done(go(shop, "delivered"))
    for wrong in ({"good": ""}, {"good": "maybe"}, {"text": "x" * 501}):
        assert send(shopper, place, {**say, **wrong}).status_code == 422
    assert send(shopper, place, say).status_code == 303
    real = see(shop)["real"]
    assert real["answer"]["good"] is False and "odd" in real["answer"]["text"]
    page = shopper.client.get(place).text
    assert "Thank you for your answer" in page and "odd" not in page  # not even here again
    assert send(shopper, place, {**say, "good": "yes"}).status_code == 422
    assert see(shop)["real"]["answer"] == real["answer"]


def test_the_line_leads_there() -> None:
    shown = line(privacy=True, real=True).decode()
    assert 'href="/-/orders">My orders' in shown
    assert "/-/orders" not in line(privacy=True, real=False).decode()
    assert 'href="/-/orders?lang=so">Dalabyadayda' in line(
        privacy=True, real=True, language="so"
    ).decode()  # fmt: skip
