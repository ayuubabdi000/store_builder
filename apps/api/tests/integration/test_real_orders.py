"""Ordering for real, and paying the owner directly (Story 4, FR-407 to FR-413, FR-422)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import html
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from store_builder.commerce.ending import end_due
from store_builder.commerce.shop_api import COOKIE
from store_builder.core.database import DatabaseUnavailable, HostedData, RetentionData
from tests.integration.test_orders import Shopper, edit, gateway, products, shopper, store
from tests.real import (
    ME,
    agreed,
    details,
    go_real,
    order_now,
    real_orders,
    selling,
    send,
    show_version,
)
from tests.shop import Shop


def text_of(answer: Any) -> str:
    return html.unescape(answer.text)


def pieces(shop: Shop, product: dict, quantity: int) -> None:
    body = {"product_id": product["id"], "variant_id": None, "quantity": quantity}
    seen = shop.client.put(f"{shop.path}/stock", json={**body, "seen": None})
    assert seen.status_code == 200, seen.text


def left(shop: Shop) -> int:
    [one] = shop.records("stock")
    return int(one["quantity"])


def test_the_whole_way_with_mobile_money(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    leading = shopper.client.get("/checkout", follow_redirects=False)
    assert (leading.status_code, leading.headers["location"]) == (303, "/-/order")
    # Without a cart there is nothing to order.
    empty = shopper.client.get("/-/order", follow_redirects=False)
    assert (empty.status_code, empty.headers["location"]) == (303, "/cart")

    shopper.put(products[0], 2)
    goods = 2 * products[0]["price_minor"]
    form = shopper.client.get("/-/order")
    assert form.status_code == 200 and form.headers["cache-control"] == "no-store"
    # The address of a private page goes to no other page, and no window can look into it.
    assert form.headers["referrer-policy"] == "origin"
    assert form.headers["cross-origin-opener-policy"] == "same-origin"
    for words in ("Hodan", "1 day", "$1.50", "Bakara market", "EVC Plus", "up to $50",
                  "30 days after", "Sold by Asha Ali, and not by Store Builder", "/-/info",
                  "/-/contact"):  # fmt: skip
        assert words in text_of(form), words
    # Nobody pays before ordering. There is no field for a card or a code, and no script.
    assert "061 234 5678" not in form.text and "<script" not in form.text
    for word in ("card", "cvc", "password"):
        assert f'name="{word}' not in form.text

    given = details(shop)
    checked = send(shopper, "/-/order", {**given, "do": "check"})
    total = f"${(goods + 150) / 100:.2f}"
    for words in (f"Order for {total}", "Delivery to Hodan, 1 day", "$1.50", "Amina Yusuf",
                  "+252617654321", "green door", "EVC Plus"):  # fmt: skip
        assert words in text_of(checked), words
    assert real_orders(shop) == []  # nothing is ordered before this page
    ordering = {**given, "agreed": agreed(checked.text), "do": "order"}
    # What a browser sends besides that changes nothing.
    done = send(shopper, "/-/order", {**ordering, "total_minor": "1"})
    assert done.status_code == 303
    place = done.headers["location"]

    page = shopper.client.get(place)
    for words in (f"Pay {total} to finish your order", "061 234 5678", "Asha Ali", "Order 1",
                  "Write as the reason", "directly to the owner", "Never send anybody your PIN",
                  "47 hours", "I have paid", "A… Y…", "ending in 321",
                  "wa.me/252612345678"):  # fmt: skip
        assert words in text_of(page), words
    # Whoever finds the link learns no full name, address, or phone number.
    for words in ("Amina", "Yusuf", "765432", "green door"):
        assert words not in page.text, words

    [order] = real_orders(shop)
    assert order["step"] == "to_pay" and order["state"] == "new" and order["revision"] == 1
    assert (order["goods_minor"], order["total_minor"]) == (goods, goods + 150)
    assert order["delivery"] == {
        "kind": "area", "name": "Hodan", "price_minor": 150, "time": "1 day",
    }  # fmt: skip
    assert order["payment"] == {
        "kind": "mobile", "service": "EVC Plus", "number": "061 234 5678", "name": "Asha Ali",
    }  # fmt: skip
    assert order["customer_phone"] == "+252617654321" and order["customer_email"] is None
    assert order["pay_until"] - order["created_at"] == timedelta(hours=48)
    assert order["details_until"] - order["created_at"] == timedelta(days=180)
    assert [(one["step"], one["by"]) for one in order["steps"]] == [("to_pay", "shopper")]

    # The payment number, and a correction. Neither says that money arrived.
    assert send(shopper, place, {"do": "paid", "reference": "ab 12-345"}).status_code == 303
    page = text_of(shopper.client.get(place))
    assert "The owner is checking your payment" in page and "AB12-345" in page
    assert send(shopper, place, {"do": "paid", "reference": "AB12-345"}).status_code == 303
    assert send(shopper, place, {"do": "paid", "reference": "AB12-346"}).status_code == 303
    [order] = real_orders(shop)
    assert order["step"] == "to_check" and "pay_until" not in order
    assert order["payment"]["reference"] == "AB12-346" and "confirmed_at" not in order["payment"]
    assert [one["step"] for one in order["steps"]] == ["to_pay", "to_check", "to_check"]
    # Anything else is not taken, and what was typed stays there.
    for wrong in ("", "12", "x" * 41, "<b>1234</b>"):
        answer = send(shopper, place, {"do": "paid", "reference": wrong})
        assert answer.status_code == 422 and "<b>1234" not in answer.text
    assert send(shopper, place, {"do": "strange", "reference": "AB99999"}).status_code == 422
    assert real_orders(shop) == [order]


def test_each_field(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    shopper.put(products[0])
    right = details(shop)
    for field, wrong, words in (
        ("name", " ", "Write your name"),
        ("name", "x" * 81, "Write your name"),
        ("phone", "061 7654321", "Begin with +"),
        ("phone", "", "Begin with +"),
        ("way", "Hodan", "Choose how you get it"),
        ("way", "", "Choose how you get it"),
        ("address", " \n ", "Write where it should go"),
        ("address", "x" * 301, "Write where it should go"),
        ("email", "amina@", "Write an address like"),
        ("pay", "card", "Choose how you pay"),
    ):
        answer = send(shopper, "/-/order", {**right, field: wrong, "do": "order"})
        assert answer.status_code == 422, (field, wrong)
        assert words in text_of(answer) and 'aria-invalid="true"' in answer.text, (field, wrong)
    everything = send(shopper, "/-/order", {"do": "check"})
    assert everything.status_code == 422 and everything.text.count('class="problem" id=') == 4
    # What was typed is shown again, and can do no harm.
    bad = send(shopper, "/-/order", {**right, "name": '"><script>x</script>', "phone": "1"})
    assert "<script" not in bad.text and "&lt;script&gt;" in bad.text and "green door" in bad.text
    assert real_orders(shop) == []
    # From another website, by a script, or much too long.
    strange = {"Origin": "https://evil.example"}
    assert send(shopper, "/-/order", right, headers=strange).status_code == 403
    assert send(shopper, "/-/order", {"name": "x" * 20_000}).status_code == 413
    script = {"Sec-Fetch-Dest": "empty"}
    assert send(shopper, "/-/order", right, headers=script).status_code == 404
    assert shopper.client.get("/-/order", headers=script).status_code == 404


def test_collecting_and_an_email(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0], way="collect", email="Amina@Example.com")
    [order] = real_orders(shop)
    assert order["delivery"]["kind"] == "collect" and order["delivery"]["price_minor"] == 0
    assert order["total_minor"] == order["goods_minor"]
    assert order["customer_address"] is None and order["customer_email"] == "amina@example.com"
    assert "Bakara market" in text_of(shopper.client.get(place))


def test_cash_has_a_highest_sum(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    edit(shop, products[0], price_minor=2_425)
    shopper.put(products[0], 2)
    given = details(shop, pay="cash")
    first = text_of(shopper.client.get("/-/order"))
    assert "<dt>Without the delivery</dt><dd>$48.50</dd>" in first  # before typing anything
    # 48.50 and 1.50 for the delivery are exactly what the owner allows.
    assert send(shopper, "/-/order", {**given, "do": "check"}).status_code == 200
    shopper.put(products[0], 3)
    refused = send(shopper, "/-/order", {**given, "do": "check"})
    assert refused.status_code == 422
    assert "Cash is only possible up to $50" in text_of(refused)
    shopper.put(products[0], 2)
    place = order_now(shop, shopper, products[0], 2, pay="cash")
    [order] = real_orders(shop)
    assert order["step"] == "to_deliver" and "pay_until" not in order
    assert order["payment"] == {"kind": "cash"}
    page = text_of(shopper.client.get(place))
    assert "Please have $50 ready in cash" in page and "Payment number" not in page
    assert "received your money" not in page
    send(shopper, place, {"do": "paid", "reference": "AB12345"})
    assert real_orders(shop) == [order]


def test_opening_hours_are_not_a_waiting_time(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    sent = order_now(shop, shopper, products[0], pay="cash")
    collected = order_now(shop, shopper, products[0], pay="cash", way="collect")
    first, second = (text_of(shopper.client.get(place)) for place in (sent, collected))
    assert "It takes: 1 day." in first and "When you can collect" not in first
    assert "When you can collect it: 9 to 17." in second and "It takes" not in second


def test_a_change_in_between_is_shown_first(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    shopper.put(products[0])
    given = details(shop)

    def check() -> str:
        answer = send(shopper, "/-/order", {**given, "do": "check"})
        assert answer.status_code == 200, answer.text
        return agreed(answer.text)

    def order(seal: str) -> Any:
        return send(shopper, "/-/order", {**given, "agreed": seal, "do": "order"})

    first = check()
    edit(shop, products[0], price_minor=9_000)
    answer = order(first)
    assert answer.status_code == 409 and "Something changed" in text_of(answer)
    assert "$91.50" in text_of(answer)
    # The delivery price.
    now, second = selling(shop), agreed(answer.text)
    same = ("areas", "collect", "returns", "return_days", "pay_hours", "revision")
    body = {key: now[key] for key in same}
    body["areas"][0]["price_minor"] = 400
    assert shop.client.put(f"{shop.path}/selling", json=body).status_code == 200
    answer = order(second)
    assert answer.status_code == 409 and "$94" in text_of(answer)
    # Whom they pay.
    now, third = selling(shop), agreed(answer.text)
    now["methods"][0]["number"] = "061 999 9999"
    body = {
        "methods": [{k: v for k, v in one.items() if v is not None} for one in now["methods"]],
        "password": "a long test password",
        "revision": now["revision"],
    }
    assert shop.client.put(f"{shop.path}/selling/methods", json=body).status_code == 200
    answer = order(third)
    assert answer.status_code == 409 and real_orders(shop) == []
    fourth = agreed(answer.text)
    assert len({first, second, third, fourth}) == 4
    assert order("").status_code == 409  # without having seen the sum at all
    placed = order(fourth)
    assert placed.status_code == 303
    # Later changes of the store change no order.
    edit(shop, products[0], price_minor=1, name="Another name")
    [saved] = real_orders(shop)
    assert saved["total_minor"] == 9_400 and saved["payment"]["number"] == "061 999 9999"
    assert "Another name" not in shopper.client.get(placed.headers["location"]).text


def test_a_double_press_makes_one_order(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    pieces(shop, products[0], 5)
    shopper.put(products[0], 2)
    given = details(shop)
    seal = agreed(send(shopper, "/-/order", {**given, "do": "check"}).text)
    cookie = {"Cookie": f"{COOKIE}={shopper.client.cookies[COOKIE]}"}

    def press(_: int) -> Any:
        body = {**given, "agreed": seal, "do": "order"}
        return send(shopper, "/-/order", body, headers=cookie)

    with ThreadPoolExecutor(4) as people:
        answers = list(people.map(press, range(4)))
    assert {one.status_code for one in answers} == {303}
    assert len({one.headers["location"] for one in answers}) == 1
    assert len(real_orders(shop)) == 1 and left(shop) == 3
    assert shopper.get()["items"] == []  # the cart is empty for the next order


def test_the_last_piece(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    pieces(shop, products[0], 1)
    shopper.put(products[0])
    given = details(shop)
    seal = agreed(send(shopper, "/-/order", {**given, "do": "check"}).text)
    pieces_now = {"product_id": products[0]["id"], "variant_id": None, "quantity": 0, "seen": 1}
    assert shop.client.put(f"{shop.path}/stock", json=pieces_now).status_code == 200
    answer = send(shopper, "/-/order", {**given, "agreed": seal, "do": "order"})
    assert (answer.status_code, answer.headers["location"]) == (303, "/cart")
    assert real_orders(shop) == []


def test_the_link_is_private(
    shop: Shop, shopper: Shopper, gateway: TestClient, products: list[dict]
) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    # Another phone, without any cookie, can open it.
    other = Shopper(gateway, "bee")
    assert other.client.get(place).status_code == 200
    link = place.rpartition("/")[2]
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    for position in (0, 10, 21, 22, 30, 42):  # the order, the seal, and its very last letter
        for letter in alphabet[:4] + alphabet[-3:]:
            if letter != link[position]:
                wrong = f"{link[:position]}{letter}{link[position + 1 :]}"
                assert other.client.get(f"/-/order/{wrong}").status_code == 404, position
    for wrong in ("", "x", link + "A", link[:-1], "%00" * 43):
        answer = other.client.get(f"/-/order/{wrong}", follow_redirects=False)
        assert answer.status_code in (303, 404, 307)
    assert send(other, f"/-/order/{'A' * 43}", {"do": "paid"}).status_code == 404
    assert other.client.get(place, headers={"Sec-Fetch-Dest": "empty"}).status_code == 404
    # It is no way into another store, and the owner's stop does not end an open order.
    assert Shopper(gateway, "wax").client.get(place).status_code == 404
    assert shop.client.delete(f"{shop.path}/selling/real").status_code == 204
    assert "061 234 5678" in other.client.get(place).text
    assert send(other, place, {"do": "paid", "reference": "AB12345"}).status_code == 303


def test_a_store_never_mixes_tests_and_real_orders(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    # Prepared and allowed, but shoppers still see the version that says "test".
    go_real(shop)
    show_version(shop, real=False)
    assert shopper.client.get("/checkout", follow_redirects=False).status_code != 303
    shopper.put(products[0])
    assert shopper.client.get("/-/order").status_code == 404
    assert shopper.order().status_code == 201
    assert real_orders(shop) == []
    # The new version is online, so there are no tests any more.
    show_version(shop, real=True)
    shopper.put(products[0])
    refused = shopper.order()
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "real_store"
    # The operator stops it. The version still says "you pay the owner", so nothing is taken.

    async def stop() -> None:
        change = {"$set": {"real": {"state": "stopped", "reason": "Many complaints"}}}
        await shop.db["stores"].update_one({}, change)

    given = details(shop)
    shop.call(stop)
    assert shopper.order().status_code == 409
    for answer in (shopper.client.get("/-/order"), send(shopper, "/-/order", given)):
        assert answer.status_code == 409 and "takes no orders at the moment" in answer.text
    assert real_orders(shop) == [] and len(shop.records("orders")) == 1


def test_too_many_orders_from_one_visitor(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    one, two = ({"X-Forwarded-For": f"41.78.0.{n}"} for n in (1, 2))
    body = {"do": "paid", "reference": "AB12345"}
    answers = [send(shopper, place, body, headers=one).status_code for _ in range(12)]
    assert answers == [303] * 10 + [429] * 2
    assert send(shopper, place, body, headers=two).status_code == 303
    shopper.put(products[0])
    order = {**details(shop), "agreed": "", "do": "order"}
    answers = [send(shopper, "/-/order", order, headers=one).status_code for _ in range(12)]
    assert answers == [409] * 10 + [429] * 2
    assert send(shopper, "/-/order", order, headers=two).status_code == 409


def test_in_somali_once_it_is_approved(
    shop: Shop, shopper: Shopper, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    go_real(shop)
    shopper.put(products[0])
    # Not approved yet, so English stays.
    assert 'lang="en"' in shopper.client.get("/-/order?lang=so").text
    monkeypatch.setattr(shop.app.state.settings, "languages", "en,so")
    form = shopper.client.get("/-/order?lang=so")
    assert '<html lang="so"' in form.text and "Xaggee la geeyaa?" in form.text
    given = details(shop)
    # Another language keeps what was typed.
    kept = send(shopper, "/-/order?lang=so", {**given, "do": "change"})
    assert "Amina Yusuf" in kept.text and "green door" in kept.text and kept.status_code == 200
    checked = send(shopper, "/-/order?lang=so", {**given, "do": "check"})
    ordering = {**given, "agreed": agreed(checked.text), "do": "order"}
    place = send(shopper, "/-/order?lang=so", ordering).headers["location"]
    [order] = real_orders(shop)
    assert order["language"] == "so"
    assert "Weligaa ha u dirin" in shopper.client.get(place).text
    english = shopper.client.get(f"{place}?lang=en").text
    assert "Never send anybody" in english


def test_a_short_outage(
    shop: Shop, shopper: Shopper, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    go_real(shop)
    shopper.put(products[0])
    given = details(shop)
    seal = agreed(send(shopper, "/-/order", {**given, "do": "check"}).text)
    ordering = {**given, "agreed": seal, "do": "order"}

    async def away(*_: Any) -> None:
        raise DatabaseUnavailable("no answer from 10.0.0.9")

    with monkeypatch.context() as broken:
        broken.setattr(HostedData, "open_shop", away)
        broken.setattr(HostedData, "find_shown", away)
        broken.setattr(HostedData, "shown_at", away)
        for path in ("/", "/products", "/-/order", "/-/info"):
            page = shopper.client.get(path)
            assert page.status_code == 503 and page.headers["refresh"] == "2", path
            assert "One moment" in page.text and "10.0.0.9" not in page.text
            assert page.headers["cache-control"] == "no-store"
        # What was sent is not sent again by itself. Pressing again makes no second order.
        sent = send(shopper, "/-/order", ordering)
        assert sent.status_code == 503 and "refresh" not in sent.headers
        assert "Go back" in sent.text
        cart = shopper.client.get("/shop-api/cart")
        assert cart.status_code == 503 and cart.json()["error"]["code"] == "unavailable"
    assert send(shopper, "/-/order", ordering).status_code == 303
    assert send(shopper, "/-/order", ordering).status_code == 303
    assert len(real_orders(shop)) == 1


def test_twenty_shoppers_and_five_pieces(
    shop: Shop, gateway: TestClient, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    """And once nobody has paid in time, twenty more want the same five (FR-419)."""
    # A store takes 30 orders a minute, and these are 40.
    monkeypatch.setattr("store_builder.shopping.pages.MOST_ORDERS", 100)
    go_real(shop)
    pieces(shop, products[0], 5)
    given = details(shop)

    def everybody_orders() -> list[str]:
        shoppers = [Shopper(gateway, "bee") for _ in range(20)]
        for one in shoppers:
            assert one.put(products[0]).status_code == 200
        seals = [agreed(send(one, "/-/order", {**given, "do": "check"}).text) for one in shoppers]

        def order(number: int) -> str:
            body = {**given, "agreed": seals[number], "do": "order"}
            answer = send(shoppers[number], "/-/order", body)
            assert answer.status_code == 303, answer.text
            return str(answer.headers["location"])

        with ThreadPoolExecutor(20) as people:
            return list(people.map(order, range(20)))

    for round_of in (1, 2):
        places = everybody_orders()
        assert places.count("/cart") == 15 and left(shop) == 0
        assert len({one for one in places if one != "/cart"}) == 5
        mine = real_orders(shop)
        assert [one["number"] for one in mine] == list(range(1, round_of * 5 + 1))
        later = datetime.now(UTC) + timedelta(hours=49)
        assert shop.call(end_due, RetentionData(shop.db), later) == 5
        assert left(shop) == 5


def test_a_store_from_before_all_this(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    """Its version knows nothing of real orders, and its owner has prepared nothing (NFR-405)."""
    show_version(shop, real=False)

    async def older() -> None:
        change = {"$unset": {"settings.real": "", "settings.language": "", "settings.listed": ""}}
        await shop.db["store_configs"].update_many({}, change)
        await shop.db["selling"].delete_many({})

    shop.call(older)
    shopper.put(products[0])
    assert shopper.order().status_code == 201
    [order] = shop.records("orders")
    assert order["is_test"] is True and "step" not in order and "payment" not in order
    listed = shop.client.get(f"{shop.path}/orders").json()
    assert listed["waiting"] is None and listed["orders"][0]["real"] is None
    body = {"state": "done", "revision": 1}
    assert shop.post("orders/1/state", body).status_code == 200
