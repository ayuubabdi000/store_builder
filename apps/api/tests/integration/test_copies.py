"""Several copies of a store beside each other, and every change without a closed door
(015, FR-1408, FR-1409, FR-1418)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import time
from dataclasses import replace
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from store_builder.core.database import Hosted, HostedData
from store_builder.deployments import copies as program
from store_builder.deployments.copies import Shops
from tests.fakes.sandbox import FakeStore
from tests.integration.test_deployments import add_version, publish, view
from tests.integration.test_hosting import hosted, made, open_page, page_of, shops, store, until
from tests.integration.test_provisioning import own_store
from tests.shop import Shop


class Pretended:
    """Takes the place of Preview. The test decides when it is ready, and how much it works."""

    made: list["Pretended"]

    def __init__(self, where: Any, store: Any, *_: Any) -> None:
        self.where, self.store_id = where, store.store_id
        self.state, self.busy = "starting", 0
        self.task = asyncio.create_task(asyncio.Event().wait())
        type(self).made.append(self)

    @property
    def gone(self) -> bool:
        return bool(self.task.cancelling()) or self.task.done()


@pytest.fixture
def pretended(monkeypatch: pytest.MonkeyPatch) -> list[Pretended]:
    Pretended.made = []
    monkeypatch.setattr(program, "Preview", Pretended)
    return Pretended.made


class Wishes:
    """What the database says."""

    def __init__(self, *wanted: Hosted) -> None:
        self.list = list(wanted)
        self.moved: list[Any] = []

    async def wanted(self) -> list[Hosted]:
        return list(self.list)

    async def has_moved(self, store_id: UUID, server: Any) -> None:
        self.moved.append(server)
        [one] = self.list
        assert one.moving
        self.list = [replace(one, server_id=server, copies=one.moving[2], moving=None)]


def one(copies: int = 1, server: str = "main", **more: Any) -> Hosted:
    store: Any = SimpleNamespace(store_id=uuid4())
    return Hosted(uuid4(), uuid4(), uuid4().hex, True, store, server, None, copies, **more)


def running(wishes: Wishes) -> Shops:
    here: Any = "main"
    return Shops(wishes, here, door=lambda one: one.server_id)  # type: ignore[arg-type, return-value]


def all_ready(made: list[Pretended]) -> None:
    for shop in made:
        shop.state = "ready" if shop.state == "starting" else shop.state


async def test_the_copy_with_the_least_work_gets_the_page(pretended: list[Pretended]) -> None:
    wishes = Wishes(one(copies=3))
    name, shops = wishes.list[0].deployment_id, running(wishes)
    await shops.arrange()
    assert len(pretended) == 2 and shops.ready(name) == 0  # two at once on each server
    found = shops.get(name)
    assert found and found.state == "starting"
    all_ready(pretended)
    await shops.arrange()
    await shops.arrange()
    assert len(pretended) == 3 and shops.ready(name) == 2
    all_ready(pretended)
    for shop, busy in zip(pretended, (4, 1, 2), strict=True):
        shop.busy = busy
    assert shops.get(name) is pretended[1] and shops.ready(name) == 3  # type: ignore[comparison-overlap]
    await shops.close()


async def test_one_that_stops_is_replaced(
    pretended: list[Pretended], monkeypatch: pytest.MonkeyPatch
) -> None:
    wishes = Wishes(one(copies=2))
    name, shops = wishes.list[0].deployment_id, running(wishes)
    await shops.arrange()
    all_ready(pretended)
    pretended[0].state = "ended"
    await shops.arrange()
    assert len(pretended) == 2  # not at once, so that a broken one does not go round and round
    found = shops.get(name)
    assert found is pretended[1] and shops.ready(name) == 1  # type: ignore[comparison-overlap]
    monkeypatch.setattr(program, "RETRY", 0.0)
    await shops.arrange()
    assert len(pretended) == 3
    await shops.close()


async def test_first_every_store_then_more_of_them(pretended: list[Pretended]) -> None:
    wishes = Wishes(one(copies=3), one())
    shops = running(wishes)
    await shops.arrange()
    assert {shop.store_id for shop in pretended} == {one.store.store_id for one in wishes.list}
    await shops.close()


async def test_fewer_copies_finish_their_pages(pretended: list[Pretended]) -> None:
    wishes = Wishes(one(copies=2))
    name, shops = wishes.list[0].deployment_id, running(wishes)
    await shops.arrange()
    all_ready(pretended)
    pretended[1].busy = 1
    wishes.list = [replace(wishes.list[0], copies=1)]
    await shops.arrange()
    assert shops.get(name) is pretended[0]  # type: ignore[comparison-overlap]
    await asyncio.sleep(0.15)
    assert not pretended[1].gone  # somebody still waits for a page of it
    pretended[1].busy = 0
    await asyncio.sleep(0.15)
    assert pretended[1].gone and not pretended[0].gone
    await shops.close()


async def test_the_old_ones_stay_until_all_new_ones_are_ready(
    pretended: list[Pretended],
) -> None:
    wishes = Wishes(one(copies=1, moving=("other", None, 2)))
    name, shops = wishes.list[0].deployment_id, running(wishes)
    await shops.arrange()
    old = next(shop for shop in pretended if shop.where == "main")
    old.state = "ready"
    await shops.arrange()
    new = [shop for shop in pretended if shop.where == "other"]
    assert len(new) == 2 and not wishes.moved
    new[0].state = "ready"
    await shops.arrange()
    assert not wishes.moved and not old.gone
    new[1].state = "ready"
    await shops.arrange()
    assert wishes.moved == ["other"] and shops.ready(name) == 3
    await shops.arrange()
    await asyncio.sleep(0.1)
    assert old.gone and shops.ready(name) == 2 and len(pretended) == 3
    await shops.close()


async def test_a_move_that_was_given_up(pretended: list[Pretended]) -> None:
    wishes = Wishes(one(moving=("other", None, 1)))
    name, shops = wishes.list[0].deployment_id, running(wishes)
    await shops.arrange()
    old = next(shop for shop in pretended if shop.where == "main")
    new = next(shop for shop in pretended if shop.where == "other")
    old.state = "ready"
    wishes.list = [replace(wishes.list[0], moving=None)]
    await shops.arrange()
    await asyncio.sleep(0.1)
    assert new.gone and not old.gone and shops.get(name) is old  # type: ignore[comparison-overlap]
    await shops.close()


async def test_a_closed_store_stops_at_once(pretended: list[Pretended]) -> None:
    wishes = Wishes(one(copies=2))
    shops = running(wishes)
    await shops.arrange()
    all_ready(pretended)
    pretended[0].busy = 5
    wishes.list = []
    await shops.arrange()
    assert all(shop.gone for shop in pretended)
    await shops.close()


async def test_it_ends_also_with_stores_that_have_failed(pretended: list[Pretended]) -> None:
    """Nothing is left to wait for, and that must not become an endless loop."""
    shops = running(Wishes(one(), one(copies=2)))
    await shops.arrange()
    for shop in pretended:
        shop.state = "failed"
        shop.task.cancel()
    await asyncio.sleep(0)
    await asyncio.wait_for(shops.close(), 5)
    assert all(shop.task.done() for shop in pretended)


# With real pages, as a shopper sees them.


def change(shop: Shop, **fields: Any) -> None:
    which = {"_id": own_store(shop)["_id"]}

    async def work() -> None:
        how = {"$set": fields} if None not in fields.values() else {"$unset": fields}
        await shop.db["places"].update_one(which, how)

    shop.call(work)


def test_not_one_failed_page_while_it_changes(
    hosted: Shop, shops: TestClient, store: FakeStore
) -> None:
    assert publish(hosted, made(hosted))["status"] == "succeeded"
    host, seen = str(view(hosted)["url"]).removeprefix("http://"), []

    def open_until(copies: int) -> None:
        end = time.monotonic() + 20
        while store.open_now != copies:
            assert time.monotonic() < end, (store.open_now, copies)
            seen.append(open_page(shops, host).status_code)
            time.sleep(0.02)
        seen.append(open_page(shops, host).status_code)

    change(hosted, size=3)
    open_until(3)
    assert store.starts == 3
    change(hosted, size=None)
    open_until(1)
    assert set(seen) == {200}
    # A new version is tested with one copy, and then gets as many as it should have.
    change(hosted, size=2)
    open_until(2)
    version = add_version(hosted)
    assert publish(hosted, version)["status"] == "succeeded"
    open_until(2)
    assert open_page(shops, host, "/store-version.json").json()["version"] == version
