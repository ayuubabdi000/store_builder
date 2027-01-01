"""Published stores on our own server: from approval to a page that shoppers open."""

import asyncio
import base64
import json
import time
from collections.abc import Callable, Iterator
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import DuplicateRecord, HostedData
from store_builder.deployments import copies
from store_builder.deployments import gateway as shops_gateway
from store_builder.deployments.gateway import create_shops
from store_builder.deployments.server import ServerPublisher
from store_builder.jobs.queue import cancel
from store_builder.previews.gateway import create_gateway
from store_builder.sandbox.provider import MOST_SHOPS
from tests.fakes.sandbox import FakeStore
from tests.integration.test_deployments import add_version, created, deploy, publish, view
from tests.integration.test_places import online
from tests.integration.test_provisioning import own_store
from tests.shop import Shop

BASE = "shops.localhost:8003"


def page_of(message: dict[str, Any]) -> dict[str, Any]:
    """What a working store answers. Its own files say which store and version it is."""
    files = {path: base64.b64decode(text) for path, text in message["files"].items()}
    if message["path"] == "/store-version.json":
        body, kind = files["public/store-version.json"], "application/json"
    else:
        brand = json.loads(files["store.config.json"])["brand"]["name"]
        body, kind = f"{brand} {PRODUCTS}".encode(), "text/html"
    headers = {"content-type": kind, "set-cookie": "theirs=1", "x-other": "1"}
    return {"status": 200, "headers": headers, "body": base64.b64encode(body).decode()}


PRODUCTS = ""


@pytest.fixture
def store() -> FakeStore:
    return FakeStore(page_of)


@pytest.fixture
def shops(app: FastAPI, store: FakeStore) -> Iterator[TestClient]:
    with TestClient(create_shops(app.state.settings, store, pause=0.02)) as client:
        yield client


@pytest.fixture
def hosted(app: FastAPI, shop: Shop, shops: TestClient) -> Iterator[Shop]:
    """An owner whose stores are published on this server."""

    async def pass_on(request: httpx.Request) -> httpx.Response:
        answer = await asyncio.to_thread(
            shops.request, request.method, str(request.url.raw_path, "ascii"),
            headers=dict(request.headers),
        )  # fmt: skip
        await asyncio.sleep(0.01)
        return httpx.Response(answer.status_code, content=answer.content)

    settings = app.state.settings
    settings.deployment_provider = "server"
    shop.publisher = ServerPublisher(HostedData(shop.db), settings, httpx.MockTransport(pass_on))
    yield shop
    settings.deployment_provider = "fake"


def made(shop: Shop) -> str:
    global PRODUCTS
    version = created(shop)
    PRODUCTS = " ".join(product["name"] for product in shop.records("products"))
    return version


def until(done: Callable[[], bool]) -> None:
    for _ in range(300):
        if done():
            return
        time.sleep(0.02)
    raise AssertionError("it never happened")


def open_page(shops: TestClient, host: str, path: str = "/", **headers: str) -> Any:
    return shops.get(path, headers={"Host": host, **headers}, follow_redirects=False)


def test_a_store_goes_online(hosted: Shop, shops: TestClient, store: FakeStore) -> None:
    version = made(hosted)
    done = publish(hosted, version)
    assert done["status"] == "succeeded", done
    now = view(hosted)
    assert now["is_example"] is False and now["live_version"] == 1
    host = now["url"].removeprefix("http://")
    assert host == f"bee-co-{own_store(hosted)['_id'].hex[:8]}.{BASE}"
    page = open_page(shops, host, "/products?sort=price", Cookie="a=1", RSC="1")
    assert page.status_code == 200 and "Bee & Co" in page.text
    # The store learns nothing about its visitor, and cannot set a cookie or loosen the rules.
    asked = store.sent[-1]
    assert asked["path"] == "/products?sort=price" and "cookie" not in asked["headers"]
    assert "set-cookie" not in page.headers and "x-other" not in page.headers
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert "x-robots-tag" not in page.headers  # search engines may show it
    assert shops.post("/", headers={"Host": host}).status_code == 405
    assert set(store.programs) == {"shop"} and store.open_now == 1


def test_a_new_version_takes_over_after_its_test(
    hosted: Shop, shops: TestClient, store: FakeStore
) -> None:
    first = made(hosted)
    publish(hosted, first)
    host = view(hosted)["url"].removeprefix("http://")
    second = add_version(hosted)
    assert publish(hosted, second)["status"] == "succeeded"
    assert view(hosted)["url"] == f"http://{host}"  # a store keeps its address
    assert open_page(shops, host, "/store-version.json").json()["version"] == second
    until(lambda: store.open_now == 1)  # the earlier one is closed


def test_a_bad_version_never_replaces_a_good_one(
    hosted: Shop, shops: TestClient, store: FakeStore
) -> None:
    first = made(hosted)
    publish(hosted, first)
    host = view(hosted)["url"].removeprefix("http://")

    def shows_first() -> bool:
        page = open_page(shops, host, "/store-version.json")
        return page.status_code == 200 and page.json()["version"] == first

    # It does not start at all.
    store.problem = {"problem": "build", "output": "secret path /app/work"}
    failed = publish(hosted, add_version(hosted))
    assert failed["status"] == "failed" and "/app" not in json.dumps(failed)
    assert shows_first()

    # It starts, but fails at the public address, after the switch.
    store.problem = None

    def only_in_private(message: dict[str, Any]) -> dict[str, Any]:
        answer = page_of(message)
        moved = own_store(hosted)["shown_deployment_id"] != live
        mine = json.loads(base64.b64decode(message["files"]["public/store-version.json"]))
        return {**answer, "status": 500} if moved and mine["version"] != first else answer

    live = own_store(hosted)["live_deployment_id"]
    store.page = only_in_private
    third = add_version(hosted, number=3)
    assert publish(hosted, third)["error"], "it must not go live"
    assert shows_first() and view(hosted)["live_version"] == 1
    until(lambda: store.open_now == 1)


def test_an_untested_version_is_hidden(
    hosted: Shop, shops: TestClient, store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    version = made(hosted)
    job = UUID(deploy(hosted, version).json()["job_id"])
    [deployment] = hosted.records("deployments")
    candidate = f"{deployment['_id'].hex}.{BASE}"

    async def begin() -> None:
        await hosted.db["deployments"].update_one({}, {"$set": {"status": "building"}})

    hosted.call(begin)
    until(lambda: store.starts == 1)
    for headers in ({}, {shops_gateway.PROOF: "x" * 64}):
        assert open_page(shops, candidate, **headers).status_code == 404
    # Nobody waits for a cancelled one, so it is closed.
    assert hosted.call(cancel, _store_of(hosted), job, uuid4())
    until(lambda: store.open_now == 0)


def _store_of(shop: Shop) -> Any:
    from store_builder.core.database import StoreData

    return StoreData(shop.db, own_store(shop)["_id"])


def test_a_stopped_store_comes_back(
    hosted: Shop, shops: TestClient, store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(copies, "RETRY", 0.05)
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    starts = store.starts
    assert shops.portal
    shops.portal.call(store.boxes[-1].queue.put, None)
    until(lambda: store.starts > starts)
    until(lambda: open_page(shops, host).status_code == 200)


def test_stores_open_again_after_a_restart(
    app: FastAPI, hosted: Shop, shops: TestClient, store: FakeStore
) -> None:
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    fresh = FakeStore(page_of)
    with TestClient(create_shops(app.state.settings, fresh, pause=0.02)) as again:
        until(lambda: open_page(again, host).status_code == 200)
    assert fresh.starts == 1 and fresh.open_now == 0


def test_while_a_store_opens(hosted: Shop, app: FastAPI, shops: TestClient) -> None:
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    broken = FakeStore(page_of)
    broken.problem = {"problem": "build", "output": "secret"}
    with TestClient(create_shops(app.state.settings, broken, pause=0.02)) as client:
        page = open_page(client, host)
        assert page.status_code == 503 and page.headers["refresh"]
        until(lambda: broken.starts == 1)
        time.sleep(0.2)
        assert broken.starts == 1  # it does not go round and round
        assert "secret" not in open_page(client, host).text


def test_unknown_addresses(hosted: Shop, shops: TestClient) -> None:
    for host in (BASE, f"nobody-12345678.{BASE}", "example.com", f"{uuid4().hex}.{BASE}"):
        assert open_page(shops, host).status_code == 404, host


@pytest.mark.parametrize(
    ("app_env", "test_copy", "said"),
    [
        ("production", "off", {"status": "ok"}),
        ("production", "on", {"status": "ok", "copy": True}),
        ("test", "off", {"status": "ok", "copy": True}),
    ],
)
def test_only_the_real_website_refuses_the_traffic_test(
    app: FastAPI, app_env: str, test_copy: str, said: dict[str, Any]
) -> None:
    told = app.state.settings.model_copy(update={"app_env": app_env, "test_copy": test_copy})
    shops = TestClient(create_shops(told, FakeStore(page_of)))
    assert shops.get("/_health").json() == said


def test_only_published_stores_get_a_certificate(app: FastAPI, hosted: Shop) -> None:
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    asked = {host: 200, f"nobody-12345678.{BASE}": 404, f"x.{host}": 404, BASE: 404}
    with TestClient(create_gateway(app.state.settings, FakeStore(page_of))) as gateway:
        for domain, status in asked.items():
            answer = gateway.get("/_certificate", params={"domain": domain})
            assert answer.status_code == status, domain


def test_one_store_cannot_use_up_all_visits(
    hosted: Shop, shops: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    monkeypatch.setattr(shops_gateway, "MOST_PER_STORE", 0)
    assert open_page(shops, host).status_code == 429


def test_one_visitor_cannot_close_a_store(
    hosted: Shop, shops: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    monkeypatch.setattr(shops_gateway, "MOST_PER_CLIENT", 2)

    def look(visitor: str) -> int:
        return open_page(shops, host, **{"X-Forwarded-For": visitor}).status_code

    assert [look("8.8.8.8") for _ in range(6)] == [200] * 2 + [429] * 4
    assert look("1.1.1.1") == 200


def test_only_so_many_stores_fit(hosted: Shop) -> None:
    version = made(hosted)
    for _ in range(MOST_SHOPS):
        hosted.call(online, hosted.db)
    refused = deploy(hosted, version)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "server_full"
    assert not hosted.records("deployments", {"store_id": own_store(hosted)["_id"]})


def test_two_stores_cannot_have_one_address(hosted: Shop) -> None:
    publish(hosted, made(hosted))
    [deployment] = hosted.records("deployments")
    name = own_store(hosted)["public_name"]
    data = HostedData(hosted.db)

    async def other() -> UUID:
        store = own | {"_id": uuid4(), "workspace_id": uuid4(), "public_id": uuid4().hex}
        for field in ("public_name", "shown_deployment_id"):
            store.pop(field)
        await hosted.db["stores"].insert_one(store)
        copy = deployment | {"_id": uuid4(), "job_id": uuid4(), "store_id": store["_id"]}
        await hosted.db["deployments"].insert_one(copy)
        return copy["_id"]

    own = own_store(hosted)
    theirs = hosted.call(other)
    with pytest.raises(DuplicateRecord):
        hosted.call(data.show, theirs, name)
    assert hosted.call(data.find_shown, name) == deployment["_id"]


def test_words_in_an_address_arrive_unchanged(
    hosted: Shop, shops: TestClient, store: FakeStore
) -> None:
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    path = "/search/50%25%20off%3F%20a%2Fb%20%23dambiisha%20caf%C3%A9"
    assert (
        open_page(shops, host, f"{path}?sort=name", **{"X-Store-Address": "x"}).status_code == 200
    )
    asked = store.sent[-1]
    assert asked["path"] == f"{path}?sort=name"
    # Messengers need the whole address of a picture. Only we say what it is.
    assert asked["headers"]["x-store-address"] == f"http://{host}"
