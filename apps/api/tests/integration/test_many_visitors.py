"""Many people open the same store (015, FR-1402 to FR-1407, SC-1404, SC-1406)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import base64
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import HostedData
from store_builder.deployments import gateway as shops_gateway
from store_builder.deployments import kept
from store_builder.deployments.gateway import create_shops
from tests.fakes.sandbox import FakeStore
from tests.integration.test_deployments import add_version, publish, view
from tests.integration.test_hosting import (
    hosted,
    made,
    open_page,
    page_of,
    until,
)
from tests.integration.test_provisioning import own_store
from tests.shop import Shop

PHONE = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"


@pytest.fixture
def now(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    time = [1_000.0]
    monkeypatch.setattr(kept, "clock", lambda: time[0])
    return time


@pytest.fixture
def store() -> FakeStore:
    return FakeStore(page_of)


@pytest.fixture
def shops(app: FastAPI, store: FakeStore, now: list[float]) -> Iterator[TestClient]:
    app.state.settings.traffic = "on"
    with TestClient(create_shops(app.state.settings, store, pause=0.02)) as client:
        yield client


@pytest.fixture
def host(hosted: Shop) -> str:
    assert publish(hosted, made(hosted))["status"] == "succeeded"
    return view(hosted)["url"].removeprefix("http://")


def pages_made(store: FakeStore, path: str) -> int:
    return sum(one.get("path") == path for one in store.sent)


def change(shop: Shop, **fields: Any) -> None:
    which = {"_id": own_store(shop)["_id"]}

    async def work() -> None:
        await shop.db["stores"].update_one(which, {"$set": fields})

    shop.call(work)


def test_a_thousand_visits_make_one_page(
    hosted: Shop,
    shops: TestClient,
    store: FakeStore,
    host: str,
    now: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now[0] += 60
    asked = 0
    real = HostedData.shown_at

    async def counted(self: HostedData, name: str) -> Any:
        nonlocal asked
        asked += 1
        return await real(self, name)

    monkeypatch.setattr(HostedData, "shown_at", counted)

    async def everybody() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=shops.app)
        async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}") as client:
            return await asyncio.gather(*(client.get("/products/honey") for _ in range(1_000)))

    before = pages_made(store, "/products/honey")
    assert shops.portal
    found = shops.portal.call(everybody)
    assert {one.status_code for one in found} == {200} and len({one.text for one in found}) == 1
    assert pages_made(store, "/products/honey") - before == 1
    assert asked <= 2  # which version, and whether the store is open


def test_a_change_is_there_after_ten_seconds(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float]
) -> None:
    price = 100

    def priced(message: dict[str, Any]) -> dict[str, Any]:
        body = base64.b64encode(f"costs {price}".encode()).decode()
        return {"status": 200, "headers": {"content-type": "text/html"}, "body": body}

    store.page = priced
    now[0] += 60
    for number in range(100):
        assert f"costs {price}" in open_page(shops, host, f"/products/{number}").text
    price = 200
    now[0] += 9.9
    assert "costs 100" in open_page(shops, host, "/products/1").text
    now[0] += 0.1
    for number in range(100):
        assert "costs 200" in open_page(shops, host, f"/products/{number}").text


@pytest.mark.parametrize("reason", ["owner", "operator", "unpaid", "deletion"])
def test_a_closed_store_shows_nothing_that_was_kept(
    hosted: Shop, shops: TestClient, host: str, now: list[float], reason: str
) -> None:
    now[0] += 60
    assert open_page(shops, host).status_code == 200
    change(hosted, closed_for=[reason])
    now[0] += 5
    closed = open_page(shops, host)
    assert closed.status_code == 404 and "This store is closed" in closed.text


def test_a_deleted_store_is_gone(
    hosted: Shop, shops: TestClient, host: str, now: list[float]
) -> None:
    now[0] += 60
    assert open_page(shops, host).status_code == 200
    which = {"_id": own_store(hosted)["_id"]}

    async def delete() -> None:
        await hosted.db["stores"].delete_one(which)

    hosted.call(delete)
    now[0] += 5
    assert open_page(shops, host).status_code == 404


def test_a_new_version_passes_its_test_at_once(
    hosted: Shop, shops: TestClient, host: str, now: list[float]
) -> None:
    """Publishing looks at the public address right after the change, with a clock that stands."""
    assert open_page(shops, host).status_code == 200
    second = add_version(hosted)
    done = publish(hosted, second)
    assert done["status"] == "succeeded", done
    assert open_page(shops, host, "/store-version.json").json()["version"] == second


def test_kept_pages_count_for_the_owner(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float]
) -> None:
    now[0] += 60
    before = pages_made(store, "/products/honey")
    for number in range(1, 8):
        visitor = {"User-Agent": PHONE, "X-Forwarded-For": f"41.223.1.{number}"}
        assert open_page(shops, host, "/products/honey", **visitor).status_code == 200
    assert pages_made(store, "/products/honey") - before == 1

    async def save() -> None:
        await shops.app.state.visitors.save(HostedData(hosted.db))  # type: ignore[attr-defined]

    hosted.call(save)
    [day] = hosted.records("visit_days")
    assert day["visitors"] == 7 and day["looked"] == 7


def test_photos_are_read_once_a_minute_and_then_gone(
    hosted: Shop,
    shops: TestClient,
    host: str,
    now: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from store_builder.core.errors import not_found

    times, removed = 0, False

    async def photo(*_: Any) -> bytes:
        nonlocal times
        times += 1
        if removed:
            raise not_found()
        return b"photo"

    monkeypatch.setattr(shops_gateway, "public_photo", photo)
    path = f"/images/{'0' * 8}-0000-0000-0000-{'0' * 12}"
    for width in ("400", "800"):
        for _ in range(3):
            found = open_page(shops, host, f"{path}?w={width}")
            assert found.content == b"photo" and found.headers["content-type"] == "image/webp"
            assert found.headers["cache-control"] == "public, max-age=86400"
    assert times == 2
    removed = True
    now[0] += 60
    assert open_page(shops, host, f"{path}?w=400").status_code == 404


def test_a_store_that_stops_is_opening_again(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float]
) -> None:
    """ "Opening" is no page of the store, and must not be kept."""
    now[0] += 60
    assert shops.portal
    shops.portal.call(store.boxes[-1].queue.put, None)
    until(lambda: open_page(shops, host, "/a").status_code == 503)
    shops.app.state.shops._started.clear()  # type: ignore[attr-defined]
    for key in list(shops.app.state.shops._running):  # type: ignore[attr-defined]
        shops.app.state.shops._started[key] = -100.0  # type: ignore[attr-defined]
    until(lambda: open_page(shops, host, "/a").status_code == 200)
