"""Each store opens on the server where it has its place (010, FR-917, FR-918)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import json
from collections.abc import Iterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.core.database import Hosted
from store_builder.deployments import copies
from store_builder.deployments.copies import Shops
from store_builder.sandbox.door import secret_of
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.sandbox.runner import Runner, listen
from tests.fakes.sandbox import FakeStore
from tests.integration.test_deployments import add_version, publish, view
from tests.integration.test_hosting import (
    hosted,
    made,
    open_page,
    page_of,
    shops,
    store,
    until,
)
from tests.integration.test_places import add, online
from tests.integration.test_provisioning import own_store
from tests.shop import Shop

ROOT = "an-invented-root-secret-" + "a" * 20


class Second:
    """Another server: its own Runner behind the real door."""

    def __init__(self, name: UUID, store: FakeStore, address: str) -> None:
        self.id, self.store, self.address = name, store, address


@pytest.fixture(autouse=True)
def secret(app: FastAPI) -> Iterator[None]:
    app.state.settings.hosting_secret = SecretStr(ROOT)
    yield
    app.state.settings.hosting_secret = SecretStr("")


@pytest.fixture
def second(hosted: Shop, shops: TestClient) -> Iterator[Second]:
    """The main server is full, so the next store gets its place there."""
    store = FakeStore(page_of)
    assert shops.portal
    name = hosted.call(add_now, hosted.db)
    guard = Runner(store, shops=3, programs=("shop",))
    server = shops.portal.call(listen, guard, secret_of(ROOT, str(name)), "127.0.0.1", 0)
    address = f"127.0.0.1:{server.sockets[0].getsockname()[1]}"
    hosted.call(change, hosted.db, name, address)
    for _ in range(MOST_SHOPS):
        hosted.call(online, hosted.db)
    yield Second(name, store, address)
    shops.portal.call(server.close)


async def add_now(db: Any) -> UUID:
    name = await add(db, most=2)
    await db["servers"].update_one({"_id": name}, {"$set": {"seen_at": datetime.now(UTC)}})
    return name


async def change(db: Any, name: UUID, address: str) -> None:
    await db["servers"].update_one({"_id": name}, {"$set": {"address": address}})


def host_of(shop: Shop) -> str:
    return str(view(shop)["url"]).removeprefix("http://")


def test_a_store_opens_where_it_has_its_place(
    hosted: Shop, shops: TestClient, store: FakeStore, second: Second
) -> None:
    done = publish(hosted, made(hosted))
    assert done["status"] == "succeeded", done
    [place] = hosted.records("places", {"_id": own_store(hosted)["_id"]})
    assert (place["server_id"], place["state"]) == (second.id, "used")
    # Shoppers see no difference. The page came from there, and nothing of it ran here.
    answer = open_page(shops, host_of(hosted), "/products")
    assert answer.status_code == 200 and "Bee & Co" in answer.text
    assert (second.store.starts, second.store.open_now, store.starts) == (1, 1, 0)
    # That server gets the files of the store and what a page needs. No address, no key, no owner.
    given = json.dumps(second.store.sent)
    for private in (ROOT, "mongodb://", hosted.client.get("/api/v1/auth/me").json()["email"]):
        assert private not in given


def test_a_new_version_is_tested_on_the_same_server(
    hosted: Shop, shops: TestClient, store: FakeStore, second: Second
) -> None:
    publish(hosted, made(hosted))
    host, version = host_of(hosted), add_version(hosted)
    assert publish(hosted, version)["status"] == "succeeded"
    assert host_of(hosted) == host
    assert open_page(shops, host, "/store-version.json").json()["version"] == version
    until(lambda: second.store.open_now == 1)
    assert (second.store.starts, store.starts) == (2, 0)


def test_a_server_that_does_not_answer(
    hosted: Shop, shops: TestClient, store: FakeStore, second: Second
) -> None:
    """The store is not published, and never runs on another server by itself."""
    hosted.call(change, hosted.db, second.id, "127.0.0.1:1")
    done = publish(hosted, made(hosted))
    assert done["status"] == "failed" and view(hosted)["url"] is None
    assert (second.store.starts, store.starts) == (0, 0)
    assert hosted.records("places", {"_id": own_store(hosted)["_id"]}) == []


@pytest.mark.parametrize("wrong", ["", "another-invented-root-secret-" + "b" * 20])
def test_a_wrong_secret_of_ours(
    app: FastAPI, hosted: Shop, shops: TestClient, store: FakeStore, second: Second, wrong: str
) -> None:
    # `shops` has the same settings, and reads this one when it first needs that server.
    app.state.settings.hosting_secret = SecretStr(wrong)
    assert publish(hosted, made(hosted))["status"] == "failed"
    assert (second.store.starts, store.starts) == (0, 0)


# What the program does with many servers. Nothing is started here.


class Pretended:
    """Takes the place of Preview, and is ready at once if its server is well."""

    made: list["Pretended"]

    def __init__(self, sandboxes: Any, store: Any, *_: Any) -> None:
        self.where, self.store = sandboxes, store
        self.busy = 0
        self.state = "starting" if sandboxes == "slow" else "ready"
        self.task = asyncio.create_task(asyncio.Event().wait())
        type(self).made.append(self)


@pytest.fixture
def pretended(monkeypatch: pytest.MonkeyPatch) -> type[Pretended]:
    Pretended.made = []
    monkeypatch.setattr(copies, "Preview", Pretended)
    return Pretended


def wanted(server: str, live: bool = True) -> Hosted:
    return Hosted(uuid4(), uuid4(), uuid4().hex, live, SimpleNamespace(), server, "address")  # type: ignore[arg-type]


def running(list_of: list[Hosted]) -> Shops:
    async def give() -> list[Hosted]:
        return list_of

    data: Any = SimpleNamespace(wanted=give)
    here: Any = "main"
    return Shops(data, here, door=lambda one: one.server_id)  # type: ignore[arg-type, return-value]


async def test_a_slow_server_does_not_hold_up_the_others(pretended: type[Pretended]) -> None:
    stores = [wanted("slow") for _ in range(4)] + [wanted("main"), wanted("fine")]
    shops = running(stores)
    await shops.arrange()
    assert [one.where for one in pretended.made] == ["slow", "slow", "main", "fine"]
    await shops.arrange()  # the first two still start, so the other two wait
    assert len(pretended.made) == 4
    await shops.close()


async def test_a_store_that_gets_another_place_moves(pretended: type[Pretended]) -> None:
    before = wanted("fine")
    after = Hosted(**{**vars(before), "server_id": "main", "address": None})
    stores = [before]
    shops = running(stores)
    await shops.arrange()
    stores[:] = [after]
    await shops.arrange()
    old, new = pretended.made
    assert (old.where, new.where) == ("fine", "main") and old.task.cancelling()
    assert shops.get(before.deployment_id) is new  # type: ignore[comparison-overlap]
    await shops.close()
