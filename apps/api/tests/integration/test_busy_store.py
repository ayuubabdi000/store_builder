"""A store that is full, its neighbor, and people who order in the middle of it (015, FR-1401,
FR-1408 to FR-1414, FR-1422, SC-1403)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import time
from collections.abc import Iterator
from threading import Thread
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.commerce.shop_api import COOKIE
from store_builder.core.database import HostedData
from store_builder.deployments import gateway as shops_gateway
from store_builder.deployments.line import AT_ONCE, INSIDE, LASTS, MARK, NEW, SURE, WAIT
from store_builder.deployments.server import PROOF, proof
from store_builder.previews.pages import LINE
from tests.fakes.sandbox import FakeStore
from tests.integration.test_hosting import hosted, made, open_page
from tests.integration.test_many_visitors import host, now, shops, store
from tests.shop import Shop

PERSON = {"sec-fetch-dest": "document"}


class Rush:
    """Fills the store, as if its pages took very long."""

    def __init__(self, shops: TestClient, name: str) -> None:
        self.turns = shops.app.state.turns  # type: ignore[attr-defined]
        self.portal: Any = shops.portal
        self.name, self.go = name, asyncio.Event()
        self.people: list[asyncio.Task[None]] = []

    def fill(self, waiting: int = WAIT[NEW]) -> None:
        async def one() -> None:
            async with self.turns.take(self.name, SURE):
                await self.go.wait()

        async def come() -> None:
            self.people += [asyncio.create_task(one()) for _ in range(AT_ONCE + waiting)]
            await asyncio.sleep(0.01)

        self.portal.call(come)

    def end(self) -> None:
        async def leave() -> None:
            self.go.set()
            await asyncio.gather(*self.people, return_exceptions=True)

        self.portal.call(leave)


@pytest.fixture
def rush(shops: TestClient, host: str) -> Iterator[Rush]:
    one = Rush(shops, host.partition(".")[0])
    yield one
    one.end()


def test_a_new_visitor_waits_in_line_and_gets_in(
    hosted: Shop, shops: TestClient, rush: Rush, host: str, now: list[float]
) -> None:
    now[0] += 60
    assert "set-cookie" not in open_page(shops, host, "/before", **PERSON).headers
    rush.fill()
    page = open_page(shops, host, "/new", **PERSON)
    assert page.status_code == 503 and LINE["en"][0] in page.text
    assert 4 <= int(page.headers["refresh"]) <= 8 and page.headers["retry-after"] == "30"
    assert page.headers["cache-control"] == "no-store" and "<script" not in page.text
    # What is kept is shown to everybody all the same.
    assert open_page(shops, host, "/before", **PERSON).status_code == 200
    rush.end()
    page = open_page(shops, host, "/new", **PERSON)
    assert page.status_code == 200
    given = page.headers["set-cookie"]
    assert given.startswith(f"{MARK}=") and f"Max-Age={LASTS}" in given
    for word in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert word in given
    # From now on they do not wait again, and others still do.
    rush.go = asyncio.Event()
    rush.fill()
    let_in = {**PERSON, "cookie": given.partition(";")[0]}
    answer = []
    asking = Thread(target=lambda: answer.append(open_page(shops, host, "/next", **let_in)))
    asking.start()
    time.sleep(0.2)
    assert open_page(shops, host, "/other", **PERSON).status_code == 503
    rush.end()
    asking.join(5)
    assert answer[0].status_code == 200


def test_only_a_real_cart_helps_in_the_end(
    hosted: Shop, shops: TestClient, rush: Rush, host: str, now: list[float]
) -> None:
    """Everybody can say that they have one."""
    now[0] += 60
    product = next(p for p in hosted.catalog()["products"] if not p["variants"])
    headers = {"Host": host, "Origin": f"http://{host}"}
    body = {"product_id": product["id"], "variant_id": None, "quantity": 1}
    token = shops.put("/shop-api/cart/items", json=body, headers=headers).cookies.get(COOKIE)
    if token is None:  # the client drops cookies of another host
        found = shops.put("/shop-api/cart/items", json=body, headers=headers)
        assert found.status_code == 200, found.text
        token = found.headers["set-cookie"].partition("=")[2].partition(";")[0]
    shops.cookies.clear()
    rush.fill(WAIT[INSIDE])
    began = time.monotonic()
    for cookie in ({}, {"cookie": f"{COOKIE}=made-up"}):
        assert open_page(shops, host, "/a", **PERSON, **cookie).status_code == 503
    assert time.monotonic() - began < 5  # at once, and not after waiting in the place of others

    answer: list[Any] = []
    real = {**PERSON, "cookie": f"{COOKIE}={token}"}
    asking = Thread(target=lambda: answer.append(open_page(shops, host, "/a", **real)))
    asking.start()
    time.sleep(0.3)
    assert not answer  # waits inside, and is not sent away
    rush.end()
    asking.join(5)
    assert answer[0].status_code == 200


def test_the_neighbor_and_our_own_pages_notice_nothing(
    app: FastAPI, hosted: Shop, shops: TestClient, rush: Rush, host: str, now: list[float]
) -> None:
    now[0] += 60
    rush.fill(WAIT[SURE])
    began = time.monotonic()
    for path in ("/shop-api/cart", "/-/contact"):
        assert open_page(shops, host, path).status_code == 200, path
    other = Rush(shops, "neighbor")
    other.fill(waiting=0)
    other.end()
    assert time.monotonic() - began < 3
    # A test of a new version is no shopper, and must not fail because of them.
    name = host.partition(".")[0]
    ours = {PROOF: proof(app.state.settings, name)}
    assert open_page(shops, host, "/test", **PERSON, **ours).status_code == 200
    false = {PROOF: proof(app.state.settings, "another")}
    assert open_page(shops, host, "/other", **PERSON, **false).status_code == 503


def test_there_is_no_limit_for_the_store_and_still_one_for_a_visitor(
    hosted: Shop,
    shops: TestClient,
    host: str,
    now: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now[0] += 60
    monkeypatch.setattr(shops_gateway, "MOST_PER_STORE", 5)
    monkeypatch.setattr(shops_gateway, "MOST_PER_CLIENT", 20)
    for number in range(40):
        someone = {"x-forwarded-for": f"41.223.1.{number}"}
        assert open_page(shops, host, **someone).status_code == 200
    robot = {"x-forwarded-for": "41.223.9.9"}
    found = [open_page(shops, host, **robot).status_code for _ in range(25)]
    assert found == [200] * 20 + [429] * 5
    # Whoever writes an address in front of the real one is still the same.
    false = {"x-forwarded-for": "8.8.8.8, 41.223.9.9"}
    assert open_page(shops, host, **false).status_code == 429


def test_only_sums_are_saved(
    hosted: Shop, shops: TestClient, rush: Rush, host: str, now: list[float]
) -> None:
    now[0] += 60
    hosted.call(save, shops, hosted)
    before = sums(hosted)
    person = {**PERSON, "x-forwarded-for": "41.223.1.7", "user-agent": "Somebody's phone"}
    for _ in range(5):
        open_page(shops, host, "/sums", **person)
    rush.fill()
    open_page(shops, host, "/more", **person)
    hosted.call(save, shops, hosted)
    hosted.call(save, shops, hosted)  # nothing is added twice
    after = sums(hosted)
    assert {k: after[k] - before.get(k, 0) for k in ("pages", "kept", "waited")} == {
        "pages": 5, "kept": 4, "waited": 1,
    }  # fmt: skip
    for record in hosted.records("store_loads"):
        assert record.keys() <= {
            "_id", "store_id", "minute", "at", "pages", "kept", "made_ms", "waited",
        }  # fmt: skip


async def save(shops: TestClient, shop: Shop) -> None:
    await shops.app.state.loads.save(HostedData(shop.db))  # type: ignore[attr-defined]


def sums(shop: Shop) -> dict[str, int]:
    found: dict[str, int] = {}
    for record in shop.records("store_loads"):
        for name in ("pages", "kept", "made_ms", "waited"):
            found[name] = found.get(name, 0) + record.get(name, 0)
    return found


def test_fifty_orders_in_the_middle_of_it(
    hosted: Shop, shops: TestClient, rush: Rush, host: str, now: list[float]
) -> None:
    """All of them, each once, and more than a store may take without the switch (SC-1403)."""
    now[0] += 60
    product = next(p for p in hosted.catalog()["products"] if not p["variants"])
    rush.fill(WAIT[SURE])
    origin = f"http://{host}"

    async def order(client: httpx.AsyncClient, number: int) -> int:
        who = {"Origin": origin, "x-forwarded-for": f"41.223.2.{number}"}
        body = {"product_id": product["id"], "variant_id": None, "quantity": 1}
        put = await client.put("/shop-api/cart/items", json=body, headers=who)
        token = put.headers["set-cookie"].partition(";")[0]
        sent = {**who, "cookie": token}
        check = (await client.get("/shop-api/cart", headers=sent)).json()["price_check"]
        customer = {"name": "Asha", "email": f"a{number}@example.com", "price_check": check}
        one = await client.post("/shop-api/orders", json=customer, headers=sent)
        again = await client.post("/shop-api/orders", json=customer, headers=sent)
        assert again.status_code in (200, 201), again.text
        return one.status_code

    async def everybody() -> list[int]:
        transport = httpx.ASGITransport(app=shops.app)
        clients = [httpx.AsyncClient(transport=transport, base_url=origin) for _ in range(50)]
        return await asyncio.gather(*(order(one, n) for n, one in enumerate(clients)))

    assert shops.portal
    assert set(shops.portal.call(everybody)) == {201}
    orders = hosted.records("orders")
    assert sorted(one["number"] for one in orders) == list(range(1, 51))
    assert {one["total_minor"] for one in orders} == {product["price_minor"]}
