"""A store at an address of its own: proof, both addresses, and losing it (006, FR-520, FR-521)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import DomainData, HostedData
from store_builder.deployments.domains import (
    Look,
    Unclear,
    after,
    clean_address,
    look_again,
    new_domain,
)
from store_builder.deployments.gateway import create_shops
from tests.fakes.sandbox import FakeStore
from tests.integration.test_operator import owner
from tests.integration.test_orders import BASE, Shopper, products, store
from tests.real import show_version
from tests.shop import Shop

SERVER = {"203.0.113.9"}
PASSWORD = "a long test password"


class FakeNames:
    def __init__(self) -> None:
        self.lines: dict[str, list[str]] = {}
        self.leads: dict[str, set[str]] = {f"look.{BASE.partition(':')[0]}": SERVER}
        self.silent = False

    async def texts(self, name: str) -> list[str]:
        if self.silent:
            raise Unclear("silent")
        return self.lines.get(name, [])

    async def places(self, name: str) -> set[str]:
        if self.silent:
            raise Unclear("silent")
        return self.leads.get(name, set())


@pytest.fixture
def names(app: FastAPI, shop: Shop) -> FakeNames:
    app.state.settings.own_addresses = "on"
    app.state.names = FakeNames()
    return app.state.names


@pytest.fixture
def gateway(app: FastAPI, names: FakeNames, store: FakeStore) -> Iterator[TestClient]:
    with TestClient(create_shops(app.state.settings, store, pause=60)) as running:
        yield running


def connect(shop: Shop, address: str = "honeywick.com") -> dict:
    body = {"address": address, "password": PASSWORD}
    answer = shop.client.put(f"{shop.path}/domain", json=body)
    assert answer.status_code == 200, answer.text
    return answer.json()


def look(shop: Shop) -> dict:
    return shop.client.post(f"{shop.path}/domain/look").json()


def prove(shop: Shop, names: FakeNames, address: str = "honeywick.com") -> dict:
    seen = connect(shop, address)
    names.lines[seen["record_name"]] = ["v=other", seen["record_value"]]
    names.leads[address] = SERVER
    return look(shop)


def test_how_an_address_is_written() -> None:
    for typed in ("honeywick.com", " https://www.HoneyWick.com/shop?a=1 ", "www.honeywick.com"):
        assert clean_address(typed) == "honeywick.com"
    assert clean_address("bücher.de") == "xn--bcher-kva.de"
    for wrong in ("", "honeywick", "10.0.0.1", "a b.com", "-x.com", "x..com", "x" * 250 + ".com"):
        assert clean_address(wrong) is None, wrong


def test_the_steps(shop: Shop, products: list[dict], names: FakeNames) -> None:
    seen = connect(shop)
    assert (seen["state"], seen["places"]) == ("waiting", sorted(SERVER))
    assert look(shop)["problem"] == "no_proof"
    names.lines[seen["record_name"]] = ["store-builder=somebody-else"]
    assert look(shop)["problem"] == "no_proof"
    names.lines[seen["record_name"]].append(seen["record_value"])
    assert look(shop)["problem"] == "leads_nowhere"
    names.leads["honeywick.com"] = SERVER | {"198.51.100.1"}
    assert look(shop)["problem"] == "leads_elsewhere"
    names.leads["honeywick.com"] = SERVER
    done = look(shop)
    assert (done["state"], done["problem"], done["proven"]) == ("works", None, True)
    names.silent = True
    assert shop.client.post(f"{shop.path}/domain/look").status_code == 503
    assert shop.records("stores")[0]["domain"]["state"] == "works"


def test_only_one_store_gets_it(
    app: FastAPI, shop: Shop, products: list[dict], names: FakeNames, owner: Any
) -> None:
    assert prove(shop, names)["state"] == "works"
    other = owner.add_store("Wax")
    body = {"address": "honeywick.com", "password": PASSWORD}
    from tests.filled import PASSWORD as THEIRS

    seen = owner.client.put(f"{other.path}/domain", json={**body, "password": THEIRS}).json()
    # Leading to our server is no proof, and the line of the other store neither.
    assert owner.client.post(f"{other.path}/domain/look").json()["problem"] == "no_proof"
    names.lines[seen["record_name"]].append(seen["record_value"])
    taken = owner.client.post(f"{other.path}/domain/look").json()
    assert (taken["state"], taken["problem"]) == ("waiting", "taken")
    for path in ("domain", "domain/look"):
        assert owner.client.get(f"{shop.path}/{path}").status_code in (404, 405)


def test_no_address_of_ours(shop: Shop, products: list[dict], names: FakeNames) -> None:
    for wrong in (f"evil.{BASE.partition(':')[0]}", "localhost", "nonsense"):
        body = {"address": wrong, "password": PASSWORD}
        assert shop.client.put(f"{shop.path}/domain", json=body).status_code == 422, wrong
    body = {"address": "honeywick.com", "password": "wrong"}
    assert shop.client.put(f"{shop.path}/domain", json=body).status_code == 403


def test_both_addresses_work(
    shop: Shop, products: list[dict], names: FakeNames, gateway: TestClient
) -> None:
    prove(shop, names)
    own = TestClient(gateway.app, base_url="https://honeywick.com")
    own.portal = gateway.portal
    headers = {"Origin": "http://honeywick.com"}
    wish = {"product_id": products[0]["id"], "variant_id": None, "quantity": 1}
    added = own.put("/shop-api/cart/items", json=wish, headers=headers)
    assert added.status_code == 200 and added.json()["count"] == 1, added.text
    assert own.get("/shop-api/cart").json()["count"] == 1
    evil = own.put("/shop-api/cart/items", json=wish, headers={"Origin": "http://evil.com"})
    assert evil.status_code == 403
    assert own.get("/-/contact").status_code == 200
    www = own.get("https://www.honeywick.com/products?a=1", follow_redirects=False)
    assert (www.status_code, www.headers["location"]) == (302, "http://honeywick.com/products?a=1")
    unknown = own.get("https://somebody.com/", follow_redirects=False)
    assert unknown.status_code == 404


def test_the_old_address_leads_to_the_new_one(
    shop: Shop, products: list[dict], names: FakeNames, gateway: TestClient
) -> None:
    show_version(shop, real=False)
    prove(shop, names)
    old = Shopper(gateway, "bee")
    page = {"Sec-Fetch-Dest": "document"}

    def place(path: str, **headers: str) -> str | None:
        answer = old.client.get(path, headers={**page, **headers}, follow_redirects=False)
        return answer.headers.get("location") if answer.status_code == 302 else None

    assert place("/products/candle?a=b") == "http://honeywick.com/products/candle?a=b"
    assert place("/products/candle", **{"Sec-Fetch-Dest": "image"}) is None
    for stays in ("/cart", "/checkout", "/-/orders", "/-/order/abc", "/shop-api/cart"):
        assert place(stays) != f"http://honeywick.com{stays}", stays
    # Our own test of a new version looks at the old address, and gets no redirect.
    plain = old.client.get("/store-version.json", follow_redirects=False)
    assert plain.status_code != 302
    old.put(products[0])
    assert place("/products") is None  # a filled cart would be empty at the new address


def test_an_address_that_is_lost() -> None:
    now = datetime(2027, 1, 5, tzinfo=UTC)
    works = after(new_domain("honeywick.com"), Look(None), now)
    assert works["state"] == "works"
    first = after(works, Look("leads_elsewhere"), now + timedelta(hours=1))
    assert (first["state"], first["problem"]) == ("works", "leads_elsewhere")
    assert after(first, Look(None), now + timedelta(hours=2)).get("wrong_since") is None
    later = after(first, Look("leads_elsewhere"), now + timedelta(hours=20))
    assert later["state"] == "works" and later["wrong_since"] == first["wrong_since"]
    lost = after(later, Look("leads_nowhere"), now + timedelta(hours=26))
    assert lost["state"] == "lost"
    assert after(lost, Look(None), now + timedelta(days=3))["state"] == "works"


def test_certificates(shop: Shop, products: list[dict], names: FakeNames) -> None:
    prove(shop, names)

    async def known(host: str) -> Any:
        return await HostedData(shop.db).store_at(host)

    assert shop.call(known, "honeywick.com") == ("honeywick.com", "bee")
    assert shop.call(known, "www.honeywick.com") == ("honeywick.com", "bee")
    assert shop.call(known, "honeywick.com.evil.com") is None
    shop.client.delete(f"{shop.path}/domain")
    assert shop.call(known, "honeywick.com") is None


def test_switched_off(app: FastAPI, shop: Shop, products: list[dict]) -> None:
    body = {"address": "honeywick.com", "password": PASSWORD}
    assert shop.client.put(f"{shop.path}/domain", json=body).status_code == 409
    assert shop.client.get(f"{shop.path}/domain").json()["offered"] is False
