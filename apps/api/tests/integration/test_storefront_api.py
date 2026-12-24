"""A store's website reads approved products only, and only once the store is open (FR-024)."""

import json
from typing import Any
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.shop import Shop


def open_store(shop: Shop, is_open: bool = True) -> str:
    """Opens the shop's store, and returns the start of its public address."""
    [workspace] = shop.records("workspaces", {"_id": UUID(shop.path.rsplit("/", 1)[1])})
    [store] = shop.records("stores", {"workspace_id": workspace["_id"]})

    async def change() -> None:
        update = {"$set": {"public_access": is_open}}
        await shop.db["stores"].update_one({"_id": store["_id"]}, update)

    shop.call(change)
    return f"/storefront/v1/stores/{store['public_id']}"


def approve(shop: Shop) -> None:
    brand = shop.client.get(f"{shop.path}/brand").json()
    assert shop.post("brand/approve", {"revision": brand["revision"]}).status_code == 200
    done = shop.post("catalog/approve", {"version": shop.catalog()["version"]})
    assert done.json()["approved"], done.text


def test_the_catalog_is_private_until_the_store_opens(shop: Shop) -> None:
    shop.make_products()
    address = open_store(shop, False)
    get = shop.client.get
    for path in ("", "/products", "/products/x"):
        assert get(address + path).status_code == 404
    open_store(shop)
    assert get(address).status_code == 404  # nothing is approved
    assert get(f"{address}/products").json() == []
    approve(shop)
    name = shop.client.get(f"{shop.path}/brand").json()["name"]
    assert get(address).json() == {"name": name, "currency": "USD"}
    products = get(f"{address}/products").json()
    assert len(products) == len(shop.catalog()["products"])
    one = get(f"{address}/products/{products[0]['slug']}")
    assert one.json() == products[0] and one.headers["cache-control"] == "no-store"
    assert get("/storefront/v1/stores/unknown/products").status_code == 404
    open_store(shop, False)
    assert get(f"{address}/products").status_code == 404


def test_only_public_fields_are_shown_and_edits_appear_at_once(shop: Shop) -> None:
    shop.make_products()
    approve(shop)
    address = open_store(shop)
    text = shop.client.get(f"{address}/products").text
    for source in shop.records("product_sources"):
        for private in ("listing_id", "supplier_name", "url"):
            assert not source.get(private) or json.dumps(source[private])[1:-1] not in text
    for word in ("supplier", "cost", "store_id", "position", "revision", "source", "notes"):
        assert f'"{word}' not in text

    product = shop.catalog()["products"][0]
    fields = ("name", "description", "category", "price_minor", "revision")
    edit = {**{key: product[key] for key in fields}, "price_minor": 4321}
    assert shop.client.patch(f"{shop.path}/products/{product['id']}", json=edit).status_code == 200
    prices = {p["id"]: p["price_minor"] for p in shop.client.get(f"{address}/products").json()}
    assert prices[product["id"]] == 4321
    shop.client.delete(f"{shop.path}/products/{product['id']}")
    left = shop.client.get(f"{address}/products").json()
    assert product["id"] not in [p["id"] for p in left]


def test_two_stores_show_only_their_own_products(
    shop: Shop, app: FastAPI, checkpoints: Any
) -> None:
    shop.make_products()
    approve(shop)
    visitor = TestClient(app, headers=dict(shop.client.headers))
    visitor.portal = shop.client.portal
    other = Shop(app, visitor, checkpoints, "other@example.com")
    other.make_products()
    approve(other)
    one, two = open_store(shop), open_store(other)
    mine = shop.client.get(f"{one}/products").json()
    theirs = shop.client.get(f"{two}/products").json()
    assert mine and theirs
    assert not {p["id"] for p in mine} & {p["id"] for p in theirs}
