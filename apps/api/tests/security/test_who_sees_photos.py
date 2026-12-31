"""Whose photos they are, and who can see or add them (012, FR-1115, FR-1128, SC-1107)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.integration.test_accounts import browser
from tests.integration.test_helpers import code, join
from tests.integration.test_orders import gateway, products, store
from tests.integration.test_own_photos import photo, send
from tests.shop import API, Shop


def other_owner(app: FastAPI, shop: Shop) -> tuple[TestClient, str]:
    person = browser(app, shop.client)
    account = {"email": "other@example.com", "password": "a long test password"}
    assert person.post(f"{API}/auth/register", json=account).status_code == 201
    made = person.post(f"{API}/workspaces", json={"name": "Other"}).json()
    return person, f"{API}/workspaces/{made['id']}"


def test_another_owner_reaches_nothing(app: FastAPI, shop: Shop, products: list[dict]) -> None:
    shop.post("own/photos-allowed")
    number = uuid4()
    assert send(shop, products[0], photo(), number).status_code == 201
    person, theirs = other_owner(app, shop)
    assert person.post(f"{theirs}/own/photos-allowed").status_code == 204
    product = products[0]["id"]
    for answer in (
        send(shop, products[0], photo(1), by=person),  # into my store
        person.post(f"{theirs}/products/{product}/photos?id={uuid4()}", content=photo(1)),
        person.post(f"{shop.path}/own/photos-allowed"),
        person.get(f"{shop.path}/images/{number}/file"),
        person.get(f"{theirs}/images/{number}/file"),
        person.post(f"{theirs}/images/{number}/discard"),
    ):
        assert answer.status_code == 404, answer.request.url
    assert len(shop.records("store_images")) == 1


def test_helpers_only_after_the_owner(app: FastAPI, shop: Shop, products: list[dict]) -> None:
    helper = join(app, shop, products=True)
    assert code(helper.post(f"{shop.path}/own/photos-allowed")) == "only_owner"
    early = send(shop, products[0], photo(), by=helper)
    assert code(early) == "photos_not_allowed" and "Ask the owner" in early.text
    shop.post("own/photos-allowed")
    assert send(shop, products[0], photo(), by=helper).status_code == 201
    [image] = shop.records("store_images", {"own": True})
    [person] = shop.records("users", {"email": "hibo@example.com"})
    assert image["added_by"] == person["_id"]


def test_a_helper_for_orders_adds_none(app: FastAPI, shop: Shop, products: list[dict]) -> None:
    shop.post("own/photos-allowed")
    helper = join(app, shop, orders=True)
    assert code(send(shop, products[0], photo(), by=helper)) == "only_owner"


def test_shoppers_see_only_photos_of_what_is_sold(shop: Shop, products: list[dict]) -> None:
    shop.post("own/photos-allowed")
    number = send(shop, products[0], photo()).json()["id"]
    [record] = shop.records("stores")
    public = f"/storefront/v1/stores/{record['public_id']}/images/{number}"
    assert shop.client.get(public).status_code == 200
    shop.client.delete(f"{shop.path}/products/{products[0]['id']}")
    assert shop.client.get(public).status_code == 404
