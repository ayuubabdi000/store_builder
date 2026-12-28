"""Helpers get only what is in the list, whatever they try (006, FR-522 to FR-524)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.workspaces.allowed import ALLOWED
from tests.filled import PASSWORD
from tests.integration.test_accounts import browser
from tests.integration.test_discounts import real
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.real import order_now
from tests.shop import API, Shop

HELPER = f"{API}/auth/helper"
SHOP_PASSWORD = "a long test password"


def invite(shop: Shop, email: str = "hibo@example.com", **parts: bool) -> Any:
    body = {"email": email, "password": SHOP_PASSWORD, "orders": False, "products": False, **parts}
    return shop.client.post(f"{shop.path}/helpers", json=body)


def key_of(answer: Any) -> str:
    assert answer.status_code == 201, answer.text
    return answer.json()["link"].partition("#")[2]


def join(app: FastAPI, shop: Shop, email: str = "hibo@example.com", **parts: bool) -> TestClient:
    person = browser(app, shop.client)
    key = key_of(invite(shop, email, **parts))
    made = person.post(f"{HELPER}/join", json={"key": key, "password": PASSWORD})
    assert made.status_code == 201, made.text
    assert shop.path.endswith(made.json()["workspace_id"])
    return person


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


@pytest.mark.parametrize("kind", ["orders", "products", "both"])
def test_every_address(app: FastAPI, shop: Shop, products: list[dict], kind: str) -> None:
    """The list is the promise. A new address that nobody has put there is closed."""
    parts = {"orders": kind != "products", "products": kind != "orders"}
    helper = join(app, shop, **parts)  # type: ignore[arg-type]
    mine = {name for name, given in parts.items() if given}
    open_ones = 0
    start = "/api/v1/workspaces/{workspace_id}"
    workspace = shop.path.rsplit("/", 1)[1]
    for path, methods in app.openapi()["paths"].items():
        if not path.startswith(start):
            continue
        names = {part[1:-1]: str(uuid4()) for part in path.split("/") if part.startswith("{")}
        names |= {"workspace_id": workspace, "number": "999"}
        for method in methods:
            allowed = bool(mine & ALLOWED.get(f"{method.upper()} {path[len(start) :]}", set()))
            answer = helper.request(method, path.format(**names), json={})
            refused = answer.status_code == 403 and code(answer) == "only_owner"
            assert refused is not allowed, f"{method} {path}: {answer.status_code}"
            open_ones += allowed
    wanted = sum(bool(mine & parts_of) for parts_of in ALLOWED.values())
    assert open_ones == wanted  # nothing in the list is misspelled


def test_the_invitation(app: FastAPI, shop: Shop) -> None:
    assert invite(shop).status_code == 422  # for nothing at all
    wrong = shop.client.post(
        f"{shop.path}/helpers",
        json={"email": "hibo@example.com", "password": "no", "orders": True, "products": False},
    )
    assert wrong.status_code == 403
    first = key_of(invite(shop, orders=True))
    second = key_of(invite(shop, orders=True, products=True))
    person = browser(app, shop.client)
    assert person.post(f"{HELPER}/look", json={"key": first}).status_code == 410
    seen = person.post(f"{HELPER}/look", json={"key": second}).json()
    assert (seen["email"], seen["products"], seen["has_account"]) == (
        "hibo@example.com",
        True,
        False,
    )
    body = {"key": second, "password": PASSWORD}
    assert person.post(f"{HELPER}/join", json=body).status_code == 201
    assert browser(app, shop.client).post(f"{HELPER}/join", json=body).status_code == 410
    [listed] = person.get(f"{API}/workspaces").json()
    assert listed["helps"] == {"orders": True, "products": True}
    [helper] = shop.client.get(f"{shop.path}/helpers").json()["helpers"]
    assert helper["state"] == "works" and helper["expires_at"] is None
    assert code(invite(shop, orders=True)) == "helps_already"
    assert second not in str(shop.records("helpers"))


def test_somebody_with_an_account(app: FastAPI, shop: Shop) -> None:
    key = key_of(invite(shop, orders=True))
    person, other = browser(app, shop.client), browser(app, shop.client)
    for one, email in ((person, "hibo@example.com"), (other, "yusuf@example.com")):
        body = {"email": email, "password": PASSWORD}
        assert one.post(f"{API}/auth/register", json=body).status_code == 201
    assert code(other.post(f"{HELPER}/accept", json={"key": key})) == "for_somebody_else"
    assert (
        code(other.post(f"{HELPER}/join", json={"key": key, "password": PASSWORD})) == "has_account"
    )
    own = person.post(f"{API}/workspaces", json={"name": "Mine"})
    assert own.status_code == 201
    assert person.post(f"{HELPER}/accept", json={"key": key}).status_code == 200
    listed = person.get(f"{API}/workspaces").json()
    assert [one["helps"] is None for one in listed] == [True, False]


def test_at_most_five(app: FastAPI, shop: Shop) -> None:
    for number in range(5):
        assert invite(shop, f"h{number}@example.com", orders=True).status_code == 201
    assert code(invite(shop, "h5@example.com", orders=True)) == "too_many_helpers"
    assert invite(shop, "h0@example.com", products=True).status_code == 201  # the same person


def test_removed_in_the_middle_of_work(
    app: FastAPI, real: Shop, shopper: Shopper, products: list[dict]
) -> None:
    order_now(real, shopper, products[0])
    helper = join(app, real, orders=True)
    done = helper.post(f"{real.path}/orders/1/step", json={"to": "to_deliver", "revision": 1})
    assert done.status_code == 200, done.text
    assert done.json()["real"]["steps"][-1]["who"] == "you"
    seen = real.client.get(f"{real.path}/orders/1").json()
    assert seen["real"]["steps"][-1]["who"] == "hibo@example.com"
    [one] = real.client.get(f"{real.path}/helpers").json()["helpers"]
    assert real.client.delete(f"{real.path}/helpers/{one['id']}").json()["helpers"] == []
    body = {"to": "ready", "revision": 2}
    assert helper.post(f"{real.path}/orders/1/step", json=body).status_code == 404
    assert helper.get(f"{API}/workspaces").json() == []
    # What they did keeps their name.
    seen = real.client.get(f"{real.path}/orders/1").json()
    assert seen["real"]["steps"][-1]["who"] == "hibo@example.com"


def test_prices_and_stock_name_who_did_it(app: FastAPI, shop: Shop, products: list[dict]) -> None:
    helper = join(app, shop, products=True)
    product = products[0]
    body = {"product_id": product["id"], "variant_id": None, "quantity": 7, "seen": None}
    assert helper.put(f"{shop.path}/stock", json=body).status_code == 200
    lines = [
        line for one in shop.client.get(f"{shop.path}/stock").json()["products"]
        for line in one["lines"] if one["product_id"] == product["id"]
    ]  # fmt: skip
    assert lines[0]["changed"]["who"] == "hibo@example.com"


def test_only_pictures_of_products(app: FastAPI, shop: Shop, products: list[dict]) -> None:
    helper = join(app, shop, products=True)
    answer = helper.post(f"{shop.path}/images", json={"kind": "hero", "request": ""})
    assert answer.status_code == 403 and code(answer) == "only_owner"


def test_an_account_only_for_helping(app: FastAPI, shop: Shop) -> None:
    app.state.settings.allowed_emails = "somebody@example.com"
    helper = join(app, shop, orders=True)
    assert code(helper.post(f"{API}/workspaces", json={"name": "Mine"})) == "helper_only"


def test_another_store_stays_closed(app: FastAPI, shop: Shop) -> None:
    helper = join(app, shop, orders=True, products=True)
    other = browser(app, shop.client)
    other.post(f"{API}/auth/register", json={"email": "yusuf@example.com", "password": PASSWORD})
    theirs = other.post(f"{API}/workspaces", json={"name": "Theirs"}).json()["id"]
    assert helper.get(f"{API}/workspaces/{theirs}").status_code == 404
    [one] = shop.client.get(f"{shop.path}/helpers").json()["helpers"]
    path = f"{API}/workspaces/{theirs}/helpers/{one['id']}"
    assert other.delete(path).status_code == 404
    assert other.put(path, json={"orders": True, "products": True}).status_code == 404
