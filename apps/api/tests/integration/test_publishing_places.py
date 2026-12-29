"""Publishing, closing, and opening use the places on servers (010, FR-907, NFR-905)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from store_builder.core.database import Database, NoRoom, PlaceData
from store_builder.deployments import service
from store_builder.deployments.smoke import SmokeFailed
from store_builder.sandbox.provider import MOST_SHOPS
from tests.integration.test_deployments import (
    FakeModel,
    add_version,
    created,
    deploy,
    publish,
    view,
)
from tests.integration.test_hosting import hosted, made, shops, store
from tests.integration.test_places import NOW, check, online
from tests.integration.test_provisioning import own_store
from tests.shop import Shop


def place(shop: Shop) -> dict[str, Any] | None:
    found: dict[str, Any] | None = shop.call(PlaceData(shop.db).of, own_store(shop)["_id"])
    return found


def fill(shop: Shop, number: int) -> None:
    for _ in range(number):
        shop.call(online, shop.db)


def code(answer: Any) -> str:
    return str(answer.json()["error"]["code"])


def test_from_a_click_to_online(hosted: Shop) -> None:
    fill(hosted, MOST_SHOPS - 1)
    version = made(hosted)
    assert place(hosted) is None
    assert deploy(hosted, version).status_code == 202
    assert (place(hosted) or {})["state"] == "kept"  # nobody else can take it now
    with pytest.raises(NoRoom):
        hosted.call(PlaceData(hosted.db).take, uuid4(), MOST_SHOPS, datetime.now(UTC))
    publish_the_waiting(hosted)
    assert view(hosted)["live_version"] == 1
    assert (place(hosted) or {})["state"] == "used"
    assert hosted.call(check, hosted.db) == {"main": MOST_SHOPS}
    # A new version needs no second place, also on a full server.
    assert publish(hosted, add_version(hosted))["status"] == "succeeded"
    assert hosted.call(check, hosted.db) == {"main": MOST_SHOPS}


def publish_the_waiting(shop: Shop) -> None:
    assert shop.work(FakeModel())["status"] == "succeeded"


def test_a_closed_store_gives_its_place_to_another(hosted: Shop) -> None:
    fill(hosted, MOST_SHOPS - 1)
    publish(hosted, made(hosted))
    assert hosted.post("offline").status_code == 200
    fill(hosted, 1)
    refused = hosted.post("online")
    assert refused.status_code == 409 and code(refused) == "no_place"
    assert own_store(hosted)["closed_for"] == ["owner"]

    # Once somebody else closes, it comes back.
    mine = own_store(hosted)["_id"]

    async def one_closes() -> None:
        other = {"_id": {"$ne": mine}, "public_access": True}
        await hosted.db["stores"].update_one(other, {"$set": {"closed_for": ["owner"]}})

    hosted.call(one_closes)
    assert hosted.post("online").status_code == 200
    assert (place(hosted) or {})["state"] == "used"
    assert hosted.call(check, hosted.db) == {"main": MOST_SHOPS}


def test_a_failed_version_gives_its_place_back(
    hosted: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*_: Any) -> None:
        raise SmokeFailed("invented")

    version = made(hosted)
    monkeypatch.setattr(service, "smoke_test", broken)
    assert publish(hosted, version)["error"]["code"] == "publish_test"
    assert place(hosted) is None and hosted.call(check, hosted.db) == {"main": 0}


def test_a_failed_new_version_keeps_the_place_of_the_old_one(
    hosted: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*_: Any) -> None:
        raise SmokeFailed("invented")

    publish(hosted, made(hosted))
    monkeypatch.setattr(service, "smoke_test", broken)
    assert publish(hosted, add_version(hosted))["status"] == "failed"
    assert (place(hosted) or {})["state"] == "used" and view(hosted)["live_version"] == 1


def test_a_refused_click_keeps_nothing(hosted: Shop) -> None:
    made(hosted)
    assert deploy(hosted, str(uuid4())).status_code == 404
    assert deploy(hosted, add_version(hosted, passed=False)).status_code == 409
    assert place(hosted) is None


def test_a_second_click_does_not_take_the_place_away(hosted: Shop) -> None:
    version = made(hosted)
    assert deploy(hosted, version).status_code == 202
    assert deploy(hosted, version).status_code >= 400
    assert (place(hosted) or {})["state"] == "kept"


def test_the_place_ended_while_the_work_waited(
    hosted: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    version = made(hosted)
    assert deploy(hosted, version).status_code == 202

    async def ends() -> None:
        over = {"$set": {"kept_until": datetime.now(UTC) - timedelta(minutes=1)}}
        await hosted.db["places"].update_one({}, over)

    hosted.call(ends)
    fill(hosted, MOST_SHOPS)
    done = hosted.work(FakeModel())
    assert (done["status"], done["error"]["code"]) == ("failed", "server_full")
    assert view(hosted)["url"] is None and place(hosted) is None


def test_another_hosting_service_has_no_places(shop: Shop) -> None:
    publish(shop, created(shop))
    assert view(shop)["live_version"] == 1

    async def count() -> int:
        return int(await shop.db["servers"].count_documents({}))

    assert shop.call(count) == 0 and place(shop) is None


async def test_the_very_first_places_at_the_same_moment(app_db: Database) -> None:
    """Nobody has written down the main server before."""
    places = PlaceData(app_db)

    async def take(store_id: UUID) -> bool:
        try:
            await places.take(store_id, 3, NOW, kept=True)
        except NoRoom:
            return False
        return True

    assert sum(await asyncio.gather(*(take(uuid4()) for _ in range(20)))) == 3
    assert await check(app_db) == {"main": 3}
