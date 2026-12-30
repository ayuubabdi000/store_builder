"""Suppliers and purchase prices are for the owner of the store alone (FR-047; 011, FR-1021).

What shoppers get is tried in test_storefront_api.py, and what the AI gets in the tests of agents.
"""

from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.workspaces.allowed import ALLOWED
from tests.integration.test_helpers import join
from tests.shop import Shop

SECRET = {
    "supplier_name": "Hidden Hive Trading",
    "listing_id": "7340987650",
    "url": "https://www.alibaba.com/product-detail/hidden_7340987650.html",
    "cost_minor": 73_913,
    "min_quantity": 48_271,
}
PHOTO = "https://s.alicdn.com/invented.jpg"  # helpers choose pictures, so they may see it
NAMES = ("supplier_name", "cost_", "min_quantity", "listing_id", "marketplace")


@pytest.fixture
def sold(shop: Shop) -> list[dict[str, Any]]:
    shop.make_products()

    async def mark() -> None:
        await shop.db["product_sources"].update_many({}, {"$set": {**SECRET, "photo_url": PHOTO}})

    shop.call(mark)
    return shop.catalog()["products"]


def silent(answer: Any) -> None:
    for word in (*map(str, SECRET.values()), "739.13", *(f'"{name}' for name in NAMES)):
        assert word not in answer.text, f"{answer.request.method} {answer.request.url}: {word}"


def test_the_owner_sees_them(shop: Shop, sold: list[dict[str, Any]]) -> None:
    for product in sold:
        assert SECRET.items() <= product["private"].items()


def test_a_helper_sees_none_on_any_page(
    app: FastAPI, shop: Shop, sold: list[dict[str, Any]]
) -> None:
    """Every address that helpers may read, so a new one is in here by itself."""
    helper = join(app, shop, products=True, orders=True)
    looked = 0
    for one in ALLOWED:
        method, _, after = one.partition(" ")
        if method != "GET":
            continue
        after = after.replace("{product_id}", sold[0]["id"]).replace("{number}", "999")
        for part in ("job_id", "image_id", "photo_id"):
            after = after.replace(f"{{{part}}}", shop.job()["id"] if part == "job_id" else "x")
        silent(helper.get(f"{shop.path}{after}"))
        looked += 1
    assert looked > 10


def test_a_helper_sees_none_after_a_change(
    app: FastAPI, shop: Shop, sold: list[dict[str, Any]]
) -> None:
    """Each change answers with all products again."""
    helper: TestClient = join(app, shop, products=True)
    path, first = shop.path, sold[0]
    keep = ("name", "description", "category", "price_minor", "attributes", "options", "variants")
    body = {**{name: first[name] for name in keep}, "revision": first["revision"]}
    body |= {"options": [], "variants": []}
    version = helper.get(f"{path}/products").json()["version"]
    # All of them cost more than they are sold for. A helper hears that, and not how much.
    for refused in (
        helper.patch(f"{path}/products/{first['id']}", json={**body, "price_minor": 4_321}),
        helper.post(f"{path}/catalog/approve", json={"version": version}),
    ):
        assert refused.json()["error"]["code"] == "below_cost_for_owner"
        silent(refused)

    async def worth_it() -> None:
        fair = {"price_minor": 99_999, "options": [], "variants": []}
        await shop.db["products"].update_many({}, {"$set": fair})

    shop.call(worth_it)
    answers = [
        helper.patch(f"{path}/products/{first['id']}", json={**body, "price_minor": 98_765}),
        helper.post(f"{path}/products", json={**{k: body[k] for k in keep}, "name": "By hand"}),
        helper.post(f"{path}/products/{sold[1]['id']}/photo-rights", json={"confirmed": True}),
        helper.delete(f"{path}/products/{sold[2]['id']}"),
    ]
    version = helper.get(f"{path}/products").json()["version"]
    answers += [helper.post(f"{path}/catalog/approve", json={"version": version})] * 2
    for answer in answers:
        assert answer.status_code in (200, 201), answer.text
        silent(answer)
    # What is needed for pictures is still there.
    one = next(p for p in helper.get(f"{path}/products").json()["products"] if p["private"])
    assert set(one["private"]) == {"photo_url", "photo_rights_confirmed"}


def test_searching_is_only_for_the_owner(app: FastAPI, shop: Shop, sold: Any) -> None:
    helper = join(app, shop, products=True, orders=True)
    for path in ("", f"/{uuid4()}"):
        assert helper.get(f"{shop.path}/product-searches{path}").status_code == 403
