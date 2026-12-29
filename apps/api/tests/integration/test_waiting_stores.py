"""A store that finds no place says so, and goes online by itself as soon as there is one
(010, FR-917, SC-903)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI

from store_builder.core.database import PlaceData
from store_builder.deployments.waiting import publish_who_waits
from store_builder.sandbox.provider import MOST_SHOPS
from tests.integration.test_deployments import FakeModel, add_version, deploy, publish, view
from tests.integration.test_hosting import hosted, made, shops, store
from tests.integration.test_places import online
from tests.integration.test_plans import LIMITS as OWNER_LIMITS
from tests.integration.test_provisioning import own_store
from tests.integration.test_publishing_places import code, fill, place
from tests.shop import Shop


@pytest.fixture
def full(app: FastAPI, hosted: Shop) -> Iterator[Shop]:
    """No place is free, and a provider is connected."""
    app.state.settings.hosting_provider = "pretend"
    fill(hosted, MOST_SHOPS)
    yield hosted
    app.state.settings.hosting_provider = "off"


def has_plan(shop: Shop, days: int = 30) -> None:
    async def work() -> None:
        now = datetime.now(UTC)
        plan = {"name": "Small", "limits": OWNER_LIMITS, "since": now - timedelta(days=60)}
        plan |= {"paid_until": now + timedelta(days=days), "warned": [], "stopped": days < -14}
        space = await shop.db["workspaces"].find_one({"_id": workspace})
        assert space
        await shop.db["users"].update_one({"_id": space["owner_id"]}, {"$set": {"plan": plan}})

    workspace = own_store(shop)["workspace_id"]
    shop.call(work)


def waiting(shop: Shop) -> list[dict[str, Any]]:
    async def work() -> list[dict[str, Any]]:
        return await shop.db["waiting_owners"].find().to_list()

    found: list[dict[str, Any]] = shop.call(work)
    return found


def one_leaves(shop: Shop, count: int = 1) -> None:
    async def work() -> None:
        mine = {"_id": {"$ne": own_store_id}, "public_access": True}
        for _ in range(count):
            await shop.db["stores"].update_one(
                {**mine, "closed_for": {"$exists": False}}, {"$set": {"closed_for": ["owner"]}}
            )

    own_store_id = own_store(shop)["_id"]
    shop.call(work)


def look(shop: Shop) -> int:
    settings = shop.app.state.settings
    found: int = shop.call(publish_who_waits, PlaceData(shop.db), settings, datetime.now(UTC))
    return found


def test_it_waits_and_goes_online_by_itself(full: Shop) -> None:
    version = made(full)
    has_plan(full)
    refused = deploy(full, version)
    assert refused.status_code == 409 and code(refused) == "waiting_for_server"
    assert refused.json()["error"]["work_saved"] is True
    seen = view(full)
    # Nobody reads "online", and nothing looks like a failure.
    assert (seen["waits"], seen["live_version"], seen["deployments"]) == (True, None, [])
    [one] = waiting(full)
    assert one["paid"] is True and str(one["publish"]["version_id"]) == version
    assert look(full) == 0 and view(full)["waits"] is True  # still full
    one_leaves(full)
    assert look(full) == 1
    assert (place(full) or {})["state"] == "kept" and waiting(full) == []
    assert full.work(FakeModel())["status"] == "succeeded"
    seen = view(full)
    assert (seen["waits"], seen["live_version"]) == (False, 1)
    assert look(full) == 0  # once is enough


def test_without_a_plan(full: Shop) -> None:
    refused = deploy(full, made(full))
    assert code(refused) == "no_room" and waiting(full) == []
    assert view(full)["waits"] is False


def test_without_a_provider_as_before(app: FastAPI, full: Shop) -> None:
    app.state.settings.hosting_provider = "off"
    version = made(full)
    has_plan(full)
    assert code(deploy(full, version)) == "server_full" and waiting(full) == []


def test_only_what_could_be_published_waits(full: Shop) -> None:
    made(full)
    has_plan(full)
    assert code(deploy(full, add_version(full, passed=False))) == "not_checked"
    assert deploy(full, str(uuid4())).status_code == 404
    assert waiting(full) == []


def test_the_newest_wish_counts(full: Shop) -> None:
    first = made(full)
    has_plan(full)
    deploy(full, first)
    second = add_version(full)
    deploy(full, second)
    [one] = waiting(full)
    assert str(one["publish"]["version_id"]) == second


def test_the_owner_changes_their_mind(full: Shop) -> None:
    version = made(full)
    has_plan(full)
    deploy(full, version)
    assert full.client.delete(f"{full.path}/deployments/waiting").status_code == 200
    assert view(full)["waits"] is False
    one_leaves(full)
    assert look(full) == 0 and place(full) is None
    [one] = waiting(full)
    assert one["paid"] is True and "publish" not in one  # still first in line for later


def test_who_came_first_is_first(full: Shop) -> None:
    """One place is free, and somebody else has waited for longer."""
    version = made(full)
    has_plan(full)

    async def earlier() -> None:
        then = datetime.now(UTC) - timedelta(hours=1)
        wish = {"store_id": uuid4(), "version_id": uuid4(), "at": then}
        one = {"_id": uuid4(), "at": then, "paid": True, "publish": wish}
        await full.db["waiting_owners"].insert_one(one)

    full.call(earlier)
    deploy(full, version)
    one_leaves(full)
    # The store of the first is gone by now. So it is passed over, and holds up nobody.
    assert look(full) == 1 and (place(full) or {})["state"] == "kept"


def test_something_changed_while_it_waited(full: Shop) -> None:
    """A plan that is over, or a store that may not be published any more."""
    version = made(full)
    has_plan(full)
    deploy(full, version)
    has_plan(full, days=-20)
    one_leaves(full)
    assert look(full) == 0 and place(full) is None and view(full)["waits"] is False


def test_a_worker_that_stops_in_between(full: Shop, monkeypatch: pytest.MonkeyPatch) -> None:
    from store_builder.deployments import waiting as program

    version = made(full)
    has_plan(full)
    deploy(full, version)
    one_leaves(full)
    real = program.approve_and_queue

    async def stops(*values: Any) -> Any:
        await real(*values)
        raise RuntimeError("the worker stops")

    monkeypatch.setattr(program, "approve_and_queue", stops)
    with pytest.raises(RuntimeError):
        look(full)
    monkeypatch.setattr(program, "approve_and_queue", real)
    look(full)
    assert full.work(FakeModel())["status"] == "succeeded" and waiting(full) == []
    assert len(view(full)["deployments"]) == 1  # published once


def test_another_owner(full: Shop, app: FastAPI) -> None:
    from tests.filled import new_owner

    version = made(full)
    has_plan(full)
    deploy(full, version)
    other = new_owner(app, full.client, "bashir@example.com")
    answer = other.client.delete(f"{full.path}/deployments/waiting")
    assert answer.status_code == 404 and view(full)["waits"] is True
