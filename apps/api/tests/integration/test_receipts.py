"""Receipts with tax (006, FR-512 to FR-515)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import csv
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest

from tests.integration.test_discounts import new_code, real
from tests.integration.test_operator import boss, owner, secret
from tests.integration.test_orders import Shopper, edit, gateway, products, shopper, store
from tests.real import order_now, real_orders, selling, send
from tests.shop import Shop


def step(shop: Shop, number: int, to: str, **more: Any) -> Any:
    order = shop.client.get(f"{shop.path}/orders/{number}").json()
    body = {"to": to, "revision": order["revision"], **more}
    return shop.client.post(f"{shop.path}/orders/{number}/step", json=body)


def pay(shop: Shop, number: int, **more: Any) -> None:
    done = step(shop, number, "to_deliver", **more)
    assert done.status_code == 200, done.text


def send_back(shop: Shop, number: int) -> Any:
    order = shop.client.get(f"{shop.path}/orders/{number}").json()
    body = {"note": "EVC", "revision": order["revision"]}
    return shop.client.post(f"{shop.path}/orders/{number}/returned", json=body)


def papers(shop: Shop) -> list[dict]:
    return sorted(shop.records("receipts"), key=lambda one: one["number"])


def set_tax(shop: Shop, rate: int = 500, **more: Any) -> Any:
    now = selling(shop)
    body = {"rate": rate, "number": "SO-123", "address": "Bakara", "revision": now["revision"]}
    return shop.client.put(f"{shop.path}/selling/tax", json={**body, **more})


def test_a_paid_order_has_a_receipt(real: Shop, shopper: Shopper, products: list[dict]) -> None:
    assert set_tax(real).status_code == 200
    new_code(real, "EID10")
    place = order_now(real, shopper, products[0], 2, code="EID10")
    assert papers(real) == [] and "receipt" not in shopper.client.get(place).text.lower()
    pay(real, 1)
    [order], [receipt] = real_orders(real), papers(real)
    assert (receipt["number"], receipt["kind"], receipt["order_number"]) == (1, "paid", 1)
    assert receipt["total_minor"] == order["total_minor"]
    assert receipt["discount_minor"] == order["discount"]["minor"]
    [tax] = receipt["taxes"]
    whole = order["total_minor"]
    assert tax == {
        "rate": 500, "amount_minor": whole, "tax_minor": (2 * whole * 500 + 10_500) // 21_000,
    }  # fmt: skip
    # Nothing private is on it.
    for private in ("Amina", "Yusuf", "617654321", "old market"):
        assert private not in str(receipt)
    page = shopper.client.get(place).text
    assert f'href="{place}/receipt/1?lang=en"' in page
    shown = shopper.client.get(f"{place}/receipt/1")
    assert shown.status_code == 200 and "Receipt 1" in shown.text
    for part in ("SO-123", "Bakara", "Asha Ali", "Of this, 5% tax", "Discount EID10", "EVC Plus"):
        assert part in shown.text, part
    assert "Amina" not in shown.text
    assert "no-store" in shown.headers["cache-control"]


def test_who_may_read_it(
    real: Shop, gateway: Any, shopper: Shopper, products: list[dict], owner: Any
) -> None:
    first = order_now(real, shopper, products[0])
    second = order_now(real, Shopper(gateway, "bee"), products[1])
    pay(real, 1)
    pay(real, 2)
    assert shopper.client.get(f"{first}/receipt/1").status_code == 200
    # Another one's number with the own link, a number that is not there, and another store.
    for place in (f"{first}/receipt/2", f"{first}/receipt/9", f"{first}/receipt/x",
                  f"{second[:-3]}abc/receipt/2"):  # fmt: skip
        assert shopper.client.get(place).status_code == 404, place
    assert Shopper(gateway, "wax").client.get(f"{first}/receipt/1").status_code == 404
    for path in ("receipts?month=2027-01",):
        assert owner.client.get(f"{real.path}/{path}").status_code == 404
    mine = owner.add_store("Wax")
    month = f"{datetime.now(UTC):%Y-%m}"
    listed = owner.client.get(f"{mine.path}/receipts?month={month}").json()
    assert all(one["seller"] != "Asha Ali" for one in listed["receipts"] if "seller" in one)
    assert len(listed["receipts"]) <= 1  # only the example of that store


def test_a_hundred_at_once(real: Shop, gateway: Any, products: list[dict]) -> None:
    """A hundred orders give a hundred numbers in a row."""
    order_now(real, Shopper(gateway, "bee"), products[0])
    [order] = real_orders(real)

    async def many() -> None:
        from uuid import uuid4

        copies = []
        for number in range(2, 101):
            copies.append({**order, "_id": uuid4(), "cart_id": uuid4(), "number": number})
        await real.db["orders"].insert_many(copies)

    real.call(many)
    with ThreadPoolExecutor(8) as together:
        answers = list(
            together.map(
                lambda n: (
                    real.client.post(
                        f"{real.path}/orders/{n}/step", json={"to": "to_deliver", "revision": 1}
                    ).status_code
                ),
                range(1, 101),
            )
        )
    assert set(answers) == {200}
    assert [one["number"] for one in papers(real)] == list(range(1, 101))
    assert len({one["order_id"] for one in papers(real)}) == 100


def test_tests_and_unpaid_orders_have_none(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    shopper.put(products[0])
    assert shopper.order().status_code == 201
    assert shop.records("receipts") == []


def test_cash_is_confirmed_with_the_delivery(
    real: Shop, shopper: Shopper, products: list[dict]
) -> None:
    order_now(real, shopper, products[0], pay="cash")
    assert papers(real) == []
    assert step(real, 1, "delivered", paid=False).status_code == 200
    assert papers(real) == []  # nobody paid
    assert step(real, 1, "to_deliver").status_code == 200
    assert step(real, 1, "delivered", paid=True).status_code == 200
    [receipt] = papers(real)
    assert receipt["paid_with"] == ""
    # Going back and forth makes no second one.
    assert step(real, 1, "to_deliver").status_code == 200
    assert step(real, 1, "delivered").status_code == 200
    assert len(papers(real)) == 1


def test_money_that_went_back(real: Shop, shopper: Shopper, products: list[dict]) -> None:
    set_tax(real, 1000)
    place = order_now(real, shopper, products[0], 2)
    total = real_orders(real)[0]["total_minor"]
    pay(real, 1, arrived_minor=total + 300)
    [first] = papers(real)
    assert first["total_minor"] == total
    # What was paid too much was never on the receipt.
    assert send_back(real, 1).status_code == 200
    assert len(papers(real)) == 1
    assert step(real, 1, "canceled").status_code == 200
    assert len(papers(real)) == 1  # only once it was really sent
    assert send_back(real, 1).status_code == 200
    same, back = papers(real)
    assert same == first
    assert (back["number"], back["kind"], back["of"], back["total_minor"]) == (2, "back", 1, total)
    assert back["taxes"] == first["taxes"]
    page = shopper.client.get(f"{place}/receipt/2").text
    assert "Money back 2" in page and "Belongs to receipt 1" in page
    assert f'href="{place}/receipt/2?lang=en"' in shopper.client.get(place).text


def test_money_that_went_back_in_parts() -> None:
    """All papers together fit the first one to the last cent, for every rate."""
    from store_builder.commerce.receipts import _parts
    from store_builder.commerce.sums import tax_inside

    whole = [
        {"rate": 700, "amount_minor": 1001, "tax_minor": tax_inside(1001, 700)},
        {"rate": 0, "amount_minor": 333, "tax_minor": 0},
    ]
    before, sums = _parts(0, whole), [[0, 0], [0, 0]]
    for so_far in (1, 2, 100, 777, 778, 1333, 1334):
        after = _parts(so_far, whole)
        for at, ((a, t), (b, u)) in enumerate(zip(after, before, strict=True)):
            assert a >= b and t >= u
            sums[at][0] += a - b
            sums[at][1] += t - u
        before = after
    assert sums == [[1001, tax_inside(1001, 700)], [333, 0]]


def test_products_without_tax(
    real: Shop, gateway: Any, shopper: Shopper, products: list[dict]
) -> None:
    set_tax(real, 1500)
    edit(real, products[0], tax_free=True)
    shopper.put(products[1])
    order_now(real, shopper, products[0])
    pay(real, 1)
    [receipt], [order] = papers(real), real_orders(real)
    free = next(one for one in order["items"] if one.get("tax_free"))
    by_rate = {one["rate"]: one for one in receipt["taxes"]}
    assert by_rate[0]["amount_minor"] == free["line_total_minor"] and by_rate[0]["tax_minor"] == 0
    assert by_rate[1500]["amount_minor"] == order["total_minor"] - free["line_total_minor"]


def test_no_rate_and_a_changed_rate(
    real: Shop, gateway: Any, shopper: Shopper, products: list[dict]
) -> None:
    order_now(real, shopper, products[0])
    set_tax(real, 500)
    order_now(real, Shopper(gateway, "bee"), products[0])
    set_tax(real, 900)
    # The rate of the day on which it was ordered counts.
    pay(real, 1)
    pay(real, 2)
    first, second = papers(real)
    assert first["taxes"] == [] and [one["rate"] for one in second["taxes"]] == [500]
    for wrong in ({"rate": 5001}, {"rate": -1}, {"rate": 1.5}, {"number": "x" * 41}):
        assert set_tax(real, **wrong).status_code == 422, wrong
    assert set_tax(real, revision=0).status_code == 409
    set_tax(real, 0, number="", address="")
    assert papers(real) == [first, second]


def test_a_company(real: Shop, gateway: Any, shopper: Shopper, products: list[dict]) -> None:
    place = order_now(real, shopper, products[0], company="Hodan Trading", tax_number="C-77")
    pay(real, 1)
    [receipt] = papers(real)
    assert receipt["company"] == {"name": "Hodan Trading", "number": "C-77"}
    assert "Hodan Trading" in shopper.client.get(f"{place}/receipt/1").text
    # A number without a name is a mistake, and nothing at all is the usual case.
    other = Shopper(gateway, "bee")
    other.put(products[0])
    from tests.real import details

    given = details(real, tax_number="C-77")
    wrong = send(other, "/-/order", {**given, "do": "check"})
    assert wrong.status_code == 422 and "name of the company" in wrong.text


def test_the_receipt_outlives_the_details(
    real: Shop, shopper: Shopper, products: list[dict]
) -> None:
    place = order_now(real, shopper, products[0])
    pay(real, 1)
    before = papers(real)
    forgotten = real.client.post(f"{real.path}/orders/1/forget")
    if forgotten.status_code >= 400:
        assert step(real, 1, "delivered").status_code == 200
        assert real.client.post(f"{real.path}/orders/1/forget").status_code < 400
    assert papers(real) == before
    assert shopper.client.get(f"{place}/receipt/1").status_code == 200


def test_a_month(real: Shop, gateway: Any, shopper: Shopper, products: list[dict]) -> None:
    set_tax(real, 500)
    order_now(real, shopper, products[0])
    order_now(real, Shopper(gateway, "bee"), products[1])
    pay(real, 1)
    pay(real, 2)
    assert step(real, 2, "canceled").status_code == 200
    assert send_back(real, 2).status_code == 200
    month = f"{datetime.now(UTC):%Y-%m}"
    listed = real.client.get(f"{real.path}/receipts?month={month}").json()
    assert [one["number"] for one in listed["receipts"]] == [1, 2, 3]
    total = papers(real)[0]["total_minor"]
    assert listed["total_minor"] == total and listed["months"] == [month]
    assert listed["receipts"][0]["address"].endswith("/receipt/1")
    got = real.client.post(f"{real.path}/receipts/download", json={"month": month})
    assert got.status_code == 200, got.text
    with zipfile.ZipFile(io.BytesIO(got.content)) as file:
        assert sorted(file.namelist()) == ["receipts.csv", "receipts.html"]
        rows = list(csv.DictReader(io.StringIO(file.read("receipts.csv").decode("utf-8-sig"))))
        page = file.read("receipts.html").decode()
    assert [row["kind"] for row in rows] == ["paid", "paid", "back"]
    assert sum(round(float(row["total"]) * 100) for row in rows) == total
    assert "Receipt 1" in page and "Money back 3" in page and "Amina" not in page
    empty = real.client.post(f"{real.path}/receipts/download", json={"month": "2020-01"})
    assert empty.status_code == 409
    assert real.client.get(f"{real.path}/receipts?month=2020-13").status_code == 422
