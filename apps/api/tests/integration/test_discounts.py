"""Lowered prices and codes (006, FR-509 to FR-511)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest

from store_builder.commerce.lowering import Asked, asked, remember
from tests.integration.test_operator import boss, owner, secret
from tests.integration.test_orders import (
    Shopper,
    edit,
    gateway,
    products,
    shopper,
    store,
    with_sizes,
)
from tests.real import agreed, details, go_real, order_now, real_orders, send
from tests.shop import Shop

DAY = timedelta(days=1)


def now() -> datetime:
    return datetime.now(UTC)


def time(begins: float = -1, ends: float = 5, **more: Any) -> dict[str, Any]:
    """In days from now."""
    start = {"begins": (now() + begins * DAY).isoformat(), "ends": (now() + ends * DAY).isoformat()}
    return {"kind": "percent", "value": 20, **start, **more}


def agreeing(send: Any, body: dict[str, Any]) -> Any:
    """An owner who reads what they would lose, and wants it all the same (011, FR-1010)."""
    answer = send(body)
    if answer.status_code != 409 or answer.json()["error"]["code"] != "below_cost":
        return answer
    lost = sum(one["lost_minor"] for one in answer.json()["error"]["losses"])
    return send({**body, "loss_agreed": lost})


def lower(shop: Shop, product: dict, **more: Any) -> Any:
    path = f"{shop.path}/products/{product['id']}/lowered"
    return agreeing(lambda body: shop.client.put(path, json=body), time(**more))


def public(shop: Shop, product: dict) -> dict:
    [record] = shop.records("stores")
    path = f"/storefront/v1/stores/{record['public_id']}/products"
    return next(one for one in shop.client.get(path).json() if one["id"] == product["id"])


def new_code(shop: Shop, word: str = "EID10", **more: Any) -> dict:
    body = time(**{"value": 10, "word": word, **more})
    made = agreeing(lambda one: shop.client.post(f"{shop.path}/codes", json=one), body)
    assert made.status_code == 201, made.text
    return next(one for one in made.json()["codes"] if one["word"] == word.upper())


def codes(shop: Shop) -> dict[str, dict]:
    found = shop.client.get(f"{shop.path}/codes").json()["codes"]
    return {one["word"]: one for one in found}


def use(shopper: Shopper, word: str) -> Any:
    return shopper.client.put("/shop-api/cart/code", json={"word": word}, headers=shopper.headers)


def trouble(answer: Any) -> str:
    assert answer.status_code == 409, answer.text
    return answer.json()["error"]["code"]


# Lowered prices


def test_the_honest_price() -> None:
    """The lowest of the 30 days before, whatever was done in between."""
    start = datetime(2027, 3, 1, tzinfo=UTC)

    def one(price: int, earlier: list[tuple[int, int]], value: int = 20) -> Asked:
        """`earlier` are prices, and how many days before the beginning each one ended."""
        kept = [
            {
                "until": start - days * DAY,
                "prices": [{"variant_id": None, "price_minor": old}],
            }
            for old, days in earlier
        ]
        lowered = {"kind": "percent", "value": value, "begins": start, "ends": start + DAY}
        product = {"price_minor": price, "prices": kept, "lowered": lowered}
        return asked(product, start)[None]

    assert one(1000, []) == Asked(800, 1000)
    assert one(2000, [(1000, 1)]) == Asked(1600, None)  # raised the day before: no old price
    assert one(1500, [(1300, 10)]) == Asked(1200, 1300)
    assert one(1500, [(900, 31)]) == Asked(1200, 1500)  # too long ago to count
    assert one(1000, [(1200, 5)]) == Asked(800, 1000)


def test_a_lowered_price_counts_as_asked() -> None:
    """Otherwise a discount that never ends would always look new."""
    begins = datetime(2027, 3, 1, tzinfo=UTC)
    lowered = {"kind": "sum", "value": 300, "begins": begins, "ends": begins + DAY}
    product = {"price_minor": 1000, "lowered": lowered}
    kept = remember(product, begins + 3 * DAY)
    assert [(e["until"], e["prices"][0]["price_minor"]) for e in kept] == [
        (begins + DAY, 700), (begins + 3 * DAY, 1000),
    ]  # fmt: skip
    again = {**lowered, "value": 200, "begins": begins + 4 * DAY, "ends": begins + 5 * DAY}
    after = {"price_minor": 1000, "lowered": again, "prices": kept}
    assert asked(after, begins + 4 * DAY)[None] == Asked(800, None)


def test_lowering_a_price(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    product, price = products[0], products[0]["price_minor"]
    saved = lower(shop, product)
    assert saved.status_code == 200, saved.text
    mine = next(one for one in saved.json()["products"] if one["id"] == product["id"])
    less = price - (price * 20 + 50) // 100
    assert (mine["now_minor"], mine["usual_minor"], mine["price_minor"]) == (less, price, price)
    assert mine["approved"] is True and mine["lowered"]["value"] == 20
    seen = public(shop, product)
    assert (seen["price_minor"], seen["usual_minor"]) == (less, price)
    [line] = shopper.put(product, 2).json()["items"]
    assert (line["unit_price_minor"], line["usual_unit_minor"]) == (less, price)
    assert line["line_total_minor"] == 2 * less
    # It ends by itself.
    end(shop, "products", "lowered.ends")
    seen = public(shop, product)
    assert (seen["price_minor"], seen["usual_minor"]) == (price, None)
    # One that has not begun changes nothing yet, and can be taken away.
    lower(shop, product, begins=1, ends=2)
    assert public(shop, product)["price_minor"] == price
    gone = shop.client.delete(f"{shop.path}/products/{product['id']}/lowered")
    assert gone.status_code == 200
    assert next(o for o in gone.json()["products"] if o["id"] == product["id"])["lowered"] is None


def end(shop: Shop, collection: str, field: str) -> None:
    """As if time had passed."""

    async def change() -> None:
        ended = {"$set": {field: now() - timedelta(seconds=1)}}
        which = {"word": "OVER"} if collection == "codes" else {field: {"$exists": True}}
        await shop.db[collection].update_many(which, ended)

    shop.call(change)


def test_a_raised_price_is_not_usual(shop: Shop, products: list[dict]) -> None:
    product, price = products[0], products[0]["price_minor"]
    edit(shop, product, price_minor=price * 3)
    lower(shop, product, value=50)
    seen = public(shop, product)
    assert seen["price_minor"] > price and seen["usual_minor"] is None


def test_every_version_is_lowered(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    sizes = with_sizes(shop, products[0])
    assert lower(shop, products[0], kind="sum", value=1000).status_code == 422
    assert lower(shop, products[0], kind="sum", value=999).status_code == 200
    seen = {one["id"]: one for one in public(shop, products[0])["variants"]}
    assert seen[sizes["Small"]]["price_minor"] == 1 and seen[sizes["Large"]]["price_minor"] == 501
    [line] = shopper.put(products[0], variant=sizes["Large"]).json()["items"]
    assert line["unit_price_minor"] == 501


def test_wrong_times_and_values(shop: Shop, products: list[dict]) -> None:
    for wrong in (
        {"value": 0}, {"value": 91}, {"begins": 5, "ends": 4.9}, {"begins": 5, "ends": 1},
        {"ends": 400}, {"begins": -9, "ends": -1}, {"kind": "free"},
    ):  # fmt: skip
        assert lower(shop, products[0], **wrong).status_code == 422, wrong
    less = lower(shop, products[0], kind="sum", value=products[0]["price_minor"] - 1)
    assert less.status_code == 200
    now_ = next(p for p in shop.catalog()["products"] if p["id"] == products[0]["id"])
    fields = ("name", "description", "category", "availability", "attributes")
    body = {name: now_[name] for name in fields}
    body |= {"options": [], "variants": [], "revision": now_["revision"], "price_minor": 1}
    refused = shop.client.patch(f"{shop.path}/products/{products[0]['id']}", json=body)
    assert trouble(refused) == "lowered_too_much"


# Codes


def test_a_code_in_the_cart(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    code = new_code(shop, "eid10")
    assert code["word"] == "EID10" and code["used"] == 0
    assert trouble(use(shopper, "EID10")) == "cart_empty"
    before = shopper.put(products[0], 2).json()
    goods = before["total_minor"]
    wrong = use(shopper, "EID11")
    assert trouble(wrong) == "code_unknown" and shopper.get() == before
    taken = use(shopper, " eid 10 ")
    assert taken.status_code == 200, taken.text
    less = (goods * 10 + 50) // 100
    cart = taken.json()
    assert (cart["code"], cart["discount_minor"], cart["goods_minor"]) == ("EID10", less, goods)
    assert cart["total_minor"] == goods - less and cart["price_check"] != before["price_check"]
    assert shopper.get() == cart
    # More products, more discount.
    assert shopper.put(products[0], 4).json()["discount_minor"] == (2 * goods * 10 + 50) // 100
    gone = shopper.client.delete("/shop-api/cart/code", headers=shopper.headers).json()
    assert gone["code"] is None and gone["total_minor"] == 2 * goods


def test_every_reason(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    goods = shopper.put(products[0]).json()["total_minor"]
    new_code(shop, "LATER", begins=1, ends=2)
    new_code(shop, "OVER")
    new_code(shop, "BIG", smallest_minor=goods + 5)
    new_code(shop, "OFF", on=False)
    end(shop, "codes", "ends")
    reasons = {
        "LATER": "code_not_yet",
        "OVER": "code_over",
        "BIG": "code_too_little",
        "OFF": "code_unknown",
        "<b>": "code_unknown",
    }
    assert {word: trouble(use(shopper, word)) for word in reasons} == reasons
    # A cart that gets smaller keeps the code, and says what is missing.
    shopper.put(products[0], 2)
    assert use(shopper, "BIG").status_code == 200
    small = shopper.put(products[0], 1).json()
    assert (small["code_trouble"], small["code_missing_minor"]) == ("code_too_little", 5)
    assert small["discount_minor"] == 0 and small["total_minor"] == goods and small["can_order"]


def test_nobody_guesses(shopper: Shopper, products: list[dict]) -> None:
    shopper.put(products[0])
    answers = [use(shopper, f"TRY{n}").status_code for n in range(22)]
    assert answers == [409] * 20 + [429] * 2


def test_owner_rules(shop: Shop, owner: Any) -> None:
    code = new_code(shop)
    again = shop.client.post(f"{shop.path}/codes", json={**time(), "word": "eid10"})
    assert trouble(again) == "word_taken"
    for wrong in ("ab", "x" * 21, "a-b-c", "ÉÉÉ"):
        body = {**time(), "word": wrong}
        assert shop.client.post(f"{shop.path}/codes", json=body).status_code == 422
    names = ("kind", "value", "begins", "ends", "smallest_minor", "most_uses", "once_each", "on",
             "revision")  # fmt: skip
    body = {**{name: code[name] for name in names}, "value": 15}
    path = f"{shop.path}/codes/{code['id']}"
    assert shop.client.put(path, json=body).status_code == 200
    assert trouble(shop.client.put(path, json=body)) == "changed"
    assert codes(shop)["EID10"]["value"] == 15
    # Another owner sees and changes nothing, also through a store of their own.
    mine = owner.add_store("Wax")
    assert owner.client.get(f"{shop.path}/codes").status_code == 404
    assert "EID10" not in [one["word"] for one in owner.client.get(f"{mine.path}/codes").json()[
        "codes"
    ] if one["value"] == 15]  # fmt: skip
    foreign = owner.client.put(f"{mine.path}/codes/{code['id']}", json={**body, "revision": 2})
    assert foreign.status_code == 404
    product = shop.records("products")
    assert owner.client.put(f"{shop.path}/products/x/lowered", json=time()).status_code == 404
    assert product == shop.records("products")


# Orders


@pytest.fixture
def real(shop: Shop, shopper: Shopper) -> Shop:
    go_real(shop)
    return shop


def test_all_four_agree(real: Shop, shopper: Shopper, products: list[dict]) -> None:
    lower(real, products[0], value=25)
    new_code(real, "EID10")
    shopper.put(products[0], 3)
    shopper.put(products[1])
    cart = use(shopper, "EID10").json()
    given = details(real, code="EID10")
    checked = send(shopper, "/-/order", {**given, "do": "check"})
    assert "Discount with EID10" in checked.text
    done = send(shopper, "/-/order", {**given, "agreed": agreed(checked.text), "do": "order"})
    assert done.status_code == 303, done.text
    [order] = real_orders(real)
    assert order["discount"]["minor"] == cart["discount_minor"] > 0
    assert order["goods_minor"] == cart["goods_minor"]
    delivery = order["delivery"]["price_minor"]
    assert order["total_minor"] == cart["total_minor"] + delivery
    lines = order["items"]
    assert sum(one.get("discount_minor", 0) for one in lines) == order["discount"]["minor"]
    assert lines[0]["usual_minor"] == products[0]["price_minor"]
    page = shopper.client.get(done.headers["location"]).text
    assert "Discount with EID10" in page
    seen = real.client.get(f"{real.path}/orders/{order['number']}").json()
    assert (seen["code"], seen["discount_minor"]) == ("EID10", cart["discount_minor"])
    assert codes(real)["EID10"]["used"] == 1
    # What the owner changes later stays out of the order.
    real.client.delete(f"{real.path}/products/{products[0]['id']}/lowered")
    assert real_orders(real)[0] == order


def test_a_code_typed_while_ordering(real: Shop, shopper: Shopper, products: list[dict]) -> None:
    """Also for stores from before, whose cart has no field for it."""
    new_code(real, "EID10")
    shopper.put(products[0])
    wrong = send(shopper, "/-/order", {**details(real, code="NOPE"), "do": "check"})
    assert (
        wrong.status_code == 422 and "no such code" in wrong.text and 'value="NOPE"' in wrong.text
    )
    assert shopper.get()["code"] is None
    order_now(real, shopper, products[0], code="eid10")
    assert real_orders(real)[0]["discount"]["word"] == "EID10"


def test_once_for_each_number(
    real: Shop, gateway: Any, shopper: Shopper, products: list[dict]
) -> None:
    new_code(real, "ONCE", once_each=True)
    order_now(real, shopper, products[0], code="ONCE")
    [use_] = real.records("code_uses")
    assert len(use_["phone"]) == 32 and "617654321" not in str(use_)
    # The same number, written in another way, on another device.
    other = Shopper(gateway, "bee")
    other.put(products[0])
    given = details(real, code="ONCE", phone="+252617654321")
    checked = send(other, "/-/order", {**given, "do": "check"})
    assert "used with your number already" in checked.text
    assert "Discount with" not in checked.text
    done = send(other, "/-/order", {**given, "agreed": agreed(checked.text), "do": "order"})
    assert done.status_code == 303
    first, second = real_orders(real)
    assert "discount" in first and "discount" not in second
    assert second["total_minor"] > first["total_minor"]
    # Another number may use it.
    third = Shopper(gateway, "bee")
    order_now(real, third, products[0], code="ONCE", phone="+252 61 1111111")
    assert codes(real)["ONCE"]["used"] == 2


def test_the_last_use_goes_to_one(real: Shop, gateway: Any, products: list[dict]) -> None:
    new_code(real, "FIRST", most_uses=1)
    people, forms = [], []
    for n in range(5):
        one = Shopper(gateway, "bee")
        one.put(products[0])
        given = details(real, code="FIRST", phone=f"+25261000000{n}")
        checked = send(one, "/-/order", {**given, "do": "check"})
        people.append(one)
        forms.append({**given, "agreed": agreed(checked.text), "do": "order"})
    with ThreadPoolExecutor(5) as together:
        answers = list(together.map(lambda p, f: send(p, "/-/order", f), people, forms))
    used = [one for one in real_orders(real) if "discount" in one]
    assert len(used) == 1 and codes(real)["FIRST"]["used"] == 1
    assert len(real_orders(real)) == 1  # the others saw a price that was gone, and are asked again
    assert sorted(one.status_code for one in answers) == [303, 303, 303, 303, 303] or all(
        one.status_code in (303, 409) for one in answers
    )


def test_a_canceled_order_gives_it_back(
    real: Shop, gateway: Any, shopper: Shopper, products: list[dict]
) -> None:
    new_code(real, "ONCE", once_each=True, most_uses=1)
    place = order_now(real, shopper, products[0], code="ONCE")
    assert codes(real)["ONCE"]["used"] == 1
    assert send(shopper, place, {"do": "cancel"}).status_code == 303
    assert codes(real)["ONCE"]["used"] == 0 and real.records("code_uses") == []
    order_now(real, Shopper(gateway, "bee"), products[0], code="ONCE")
    assert codes(real)["ONCE"]["used"] == 1


def test_a_test_order_uses_nothing_up(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    new_code(shop, "ONCE", once_each=True, most_uses=1)
    shopper.put(products[0])
    cart = use(shopper, "ONCE").json()
    made = shopper.order()
    assert made.status_code == 201, made.text
    assert (made.json()["code"], made.json()["discount_minor"]) == ("ONCE", cart["discount_minor"])
    assert made.json()["total_minor"] == cart["total_minor"]
    assert codes(shop)["ONCE"]["used"] == 0 and shop.records("code_uses") == []


def test_a_free_order(real: Shop, shopper: Shopper, products: list[dict]) -> None:
    """A code can take off everything but the delivery."""
    new_code(real, "FREE", kind="sum", value=100_000_000)
    order_now(real, shopper, products[0], code="FREE")
    [order] = real_orders(real)
    assert order["total_minor"] == order["delivery"]["price_minor"]
    assert order["discount"]["minor"] == order["goods_minor"]
