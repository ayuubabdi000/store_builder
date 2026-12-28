"""Bringing in products from a table (006, FR-516, FR-517)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from typing import Any
from uuid import UUID

import pytest

from store_builder.commerce.table import EXAMPLE, read_table, write_table
from tests.integration.test_operator import boss, owner, secret
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.shop import Shop


def path(shop: Shop, more: str = "") -> str:
    return f"{shop.path}/products/table{more}"


def file(*rows: list[Any]) -> bytes:
    return write_table([["number", "name", "price", *rows[0]], *rows[1:]]).encode()


def look(shop: Shop, data: bytes) -> dict:
    answer = shop.client.post(path(shop, "/look"), content=data)
    assert answer.status_code == 200, answer.text
    return answer.json()


def save(shop: Shop, data: bytes, mark: str | None = None, known: str = "change") -> Any:
    mark = mark or look(shop, data)["mark"]
    return shop.client.post(path(shop), params={"mark": mark, "known": known}, content=data)


def named(shop: Shop, name: str) -> dict:
    return next(one for one in shop.catalog()["products"] if one["name"] == name)


def everything(shop: Shop) -> list[Any]:
    return [shop.records(name) for name in ("products", "stock", "events")]


@pytest.fixture
def ready(shop: Shop) -> Shop:
    shop.make_products()
    return shop


def test_looking_saves_nothing(ready: Shop) -> None:
    before = everything(ready)
    data = write_table(EXAMPLE).encode()
    seen = look(ready, data)
    assert [(one["name"], one["is_new"], one["pieces"]) for one in seen["products"]] == [
        ("Morning candle", True, 20), ("Linen shirt", True, 13),
    ]  # fmt: skip
    assert seen["mistakes"] == [] and seen["wrong"] == "" and seen["products"][1]["versions"] == 3
    assert everything(ready) == before


def test_new_products_wait_for_the_owner(
    shop: Shop, products: list[dict], shopper: Shopper
) -> None:
    data = write_table(EXAMPLE).encode()
    done = save(shop, data)
    assert done.json() == {"added": 2, "changed": 0}, done.text
    candle, shirt = named(shop, "Morning candle"), named(shop, "Linen shirt")
    assert candle["approved"] is False and candle["source"] == "manual"
    assert [one["price_minor"] for one in shirt["variants"]] == [1800, 1800, 2000]
    assert shopper.put(candle).status_code == 409  # nobody can buy it yet
    [record] = shop.records("products", {"_id": UUID(shirt["id"])})
    assert record["item_number"] == "T-1" and "item_number" not in str(shop.catalog())
    left = {one["quantity"] for one in shop.records("stock", {"product_id": record["_id"]})}
    assert left == {5, 8, 0}
    approved = shop.post("catalog/approve", {"version": shop.catalog()["version"]})
    assert approved.status_code == 200, approved.text
    assert shopper.put(candle).status_code == 200


def test_the_same_table_again(ready: Shop) -> None:
    data = write_table(EXAMPLE).encode()
    assert save(ready, data).status_code == 200
    count = len(ready.catalog()["products"])
    seen = look(ready, data)
    assert all(not one["is_new"] and one["differences"] == [] for one in seen["products"])
    assert save(ready, data).json() == {"added": 0, "changed": 0}
    assert len(ready.catalog()["products"]) == count
    # Another price and another name for the same number, and nothing about the rest.
    new = file([], ["C-1", "Evening candle", "14"])
    [one] = look(ready, new)["products"]
    assert one["differences"] == [
        {"what": "Name", "before": "Morning candle", "after": "Evening candle"},
        {"what": "Prices", "before": "12.50", "after": "14.00"},
    ]
    assert save(ready, new, known="leave").json() == {"added": 0, "changed": 0}
    assert named(ready, "Morning candle")["price_minor"] == 1250
    old = named(ready, "Morning candle")
    assert save(ready, new).json() == {"added": 0, "changed": 1}
    changed = named(ready, "Evening candle")
    assert (changed["id"], changed["price_minor"]) == (old["id"], 1400)
    for kept in ("description", "category", "attributes", "availability"):
        assert changed[kept] == old[kept], kept
    [record] = ready.records("products", {"_id": UUID(old["id"])})
    assert record["prices"][-1]["prices"][0]["price_minor"] == 1250  # for an honest old price


def test_known_by_its_name(ready: Shop) -> None:
    first = ready.catalog()["products"][0]
    data = file([], ["N-9", first["name"].upper(), "99"])
    [one] = look(ready, data)["products"]
    if first["options"]:
        assert "versions" in str(look(ready, data)["mistakes"])
        return
    assert one["is_new"] is False
    save(ready, data)
    [record] = ready.records("products", {"_id": UUID(first["id"])})
    assert record["item_number"] == "N-9" and record["price_minor"] == 9900


def test_versions_are_never_lost(ready: Shop) -> None:
    save(ready, write_table(EXAMPLE).encode())
    seen = look(ready, file([], ["T-1", "Linen shirt", "20"]))
    [one] = seen["mistakes"]
    assert seen["products"] == [] and "“option: Size”" in one["text"]


def test_wrong_rows_come_back(ready: Shop) -> None:
    data = file(
        ["pieces"], ["1", "One", "5", "3"], ["2", "Two", "free", ""], ["3", "Three", "7", "x"]
    )
    seen = look(ready, data)
    assert [(one["row"], one["column"]) for one in seen["mistakes"]] == [
        (3, "price"),
        (4, "pieces"),
    ]
    assert save(ready, data).json() == {"added": 1, "changed": 0}
    corrected = seen["wrong"].replace("free", "6").replace(",x", ",9").encode()
    assert save(ready, corrected).json() == {"added": 2, "changed": 0}
    assert named(ready, "Two")["price_minor"] == 600


def test_something_changed_in_the_meantime(ready: Shop) -> None:
    data = file([], ["1", "One", "5"])
    mark = look(ready, data)["mark"]
    assert save(ready, file([], ["1", "One", "6"]), mark).status_code == 409  # another file
    ready.client.delete(f"{ready.path}/products/{ready.catalog()['products'][0]['id']}")
    before = everything(ready)
    refused = save(ready, data, mark)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "changed"
    assert everything(ready) == before
    assert save(ready, data).status_code == 200
    assert save(ready, data, "x" * 64).status_code == 422


def test_at_most_a_hundred(ready: Shop) -> None:
    room = look(ready, file([], ["1", "One", "5"]))["room"]
    rows = [[str(n), f"Product {n}", "5"] for n in range(room + 1)]
    seen = look(ready, file([], *rows))
    assert len(seen["products"]) == room + 1 and seen["room"] == room
    refused = save(ready, file([], *rows))
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "too_many_products"
    assert save(ready, file([], *rows[:-1])).json()["added"] == room


def test_forbidden_goods(ready: Shop) -> None:
    assert save(ready, file([], ["1", "Bottle of whisky", "5"])).status_code == 200
    assert named(ready, "Bottle of whisky")["held"] is True


def test_a_price_below_its_discount(shop: Shop, products: list[dict]) -> None:
    from tests.integration.test_discounts import lower

    lower(shop, products[0], kind="sum", value=500)
    seen = look(shop, file([], ["", products[0]["name"], "4"]))
    assert seen["products"] == [] and "End the discount first" in seen["mistakes"][0]["text"]


def test_the_own_products_as_a_table(ready: Shop) -> None:
    assert ready.client.get(path(ready), params={"example": True}).text == write_table(EXAMPLE)
    save(ready, write_table(EXAMPLE).encode())
    own = ready.client.get(path(ready))
    assert 'filename="products.csv"' in own.headers["content-disposition"]
    seen = look(ready, own.content)
    assert seen["mistakes"] == [] and len(seen["products"]) == len(ready.catalog()["products"])
    assert [one["differences"] for one in seen["products"] if one["differences"]] == []
    assert len(read_table(own.content).products) == len(seen["products"])


def test_files_that_are_no_table(ready: Shop) -> None:
    for data in (b"PK\x03\x04", b"", b"x" * 1_000_002):
        answer = ready.client.post(path(ready, "/look"), content=data)
        assert answer.status_code == 422 and answer.json()["error"]["code"] == "not_a_table"


def test_only_the_owner(ready: Shop, owner: Any) -> None:
    data = file([], ["1", "One", "5"])
    mark = look(ready, data)["mark"]
    before = everything(ready)
    for answer in (
        owner.client.get(path(ready)),
        owner.client.post(path(ready, "/look"), content=data),
        owner.client.post(path(ready), params={"mark": mark, "known": "change"}, content=data),
    ):
        assert answer.status_code == 404
    assert everything(ready) == before


def test_without_a_plan(shop: Shop) -> None:
    answer = shop.client.post(path(shop, "/look"), content=file([], ["1", "One", "5"]))
    assert answer.json()["error"]["code"] == "plan_not_confirmed"
