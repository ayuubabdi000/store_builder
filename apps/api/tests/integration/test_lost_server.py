"""Stores move when their server is gone, and only one of each is ever shown (010, FR-922,
FR-923)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from store_builder.core.database import Database, PlaceData
from store_builder.hosting.watching import Watcher
from tests.fakes.sandbox import FakeStore
from tests.integration.test_deployments import publish, view
from tests.integration.test_hosting import hosted, made, open_page, shops, store, until
from tests.integration.test_places import add, online
from tests.integration.test_plans import LIMITS
from tests.integration.test_provisioning import own_store
from tests.integration.test_two_servers import Second, host_of, second, secret
from tests.integration.test_watching import NOW, WELL, Servers, one, servers, watcher
from tests.shop import Shop


async def on(db: Database, server: UUID | str, paid: int | None = None) -> UUID:
    """A store that is online on this server. Its owner paid so many days ago."""
    name, owner = await online(db), uuid4()
    here = {"_id": name, "server_id": server, "state": "used", "at": NOW}
    await db["places"].insert_one(here)
    await db["servers"].update_one({"_id": server}, {"$inc": {"used": 1}})
    record = await db["stores"].find_one({"_id": name})
    assert record
    workspace = {"_id": record["workspace_id"], "owner_id": owner, "name": "Invented"}
    await db["workspaces"].insert_one({**workspace, "created_at": NOW})
    user: dict[str, Any] = {"_id": owner, "email": f"{owner.hex}@example.com", "created_at": NOW}
    if paid is not None:
        since, until = NOW - timedelta(days=paid), NOW + timedelta(days=30)
        plan = {"name": "Small", "limits": LIMITS, "since": since, "paid_until": until}
        user["plan"] = {**plan, "warned": [], "stopped": False}
    await db["users"].insert_one({**user, "password_hash": "x" * 20})
    return name


async def where(db: Database, *stores: UUID) -> list[Any]:
    found = {one["_id"]: one["server_id"] for one in await db["places"].find().to_list()}
    return [found[one] for one in stores]


async def minutes(watching: Watcher, first: int, last: int) -> datetime:
    """The watcher looks every minute."""
    now = NOW
    for minute in range(first, last + 1):
        now = NOW + timedelta(minutes=minute)
        await watching.look(now)
    return now


async def test_its_stores_move_after_fifteen_minutes(app_db: Database, servers: Servers) -> None:
    gone, other = await add(app_db, most=3), await add(app_db, most=5)
    mine = [await on(app_db, gone, paid) for paid in (1, 2, 3)]
    servers.says |= {gone: WELL, other: WELL}
    watching = watcher(app_db, servers)
    await watching.look(NOW)
    del servers.says[gone]
    await minutes(watching, 1, 15)
    assert await where(app_db, *mine) == [gone] * 3  # a broken connection is often back soon
    assert (await one(app_db, gone))["state"] == "ready"
    await minutes(watching, 16, 16)
    assert (await one(app_db, gone))["state"] == "lost"
    assert gone not in await where(app_db, *mine)
    assert (await one(app_db, gone))["used"] == 0
    main, second = await one(app_db, "main"), await one(app_db, other)
    assert main["used"] + second["used"] == 3 and main["used"] <= main["most"]


async def test_too_little_room(app_db: Database, servers: Servers) -> None:
    """Those who paid the longest ago come first. The others wait, and move as soon as they can."""
    gone = await add(app_db, most=5)
    free, new, old, middle = [await on(app_db, gone, paid) for paid in (None, 1, 90, 30)]
    here = [await online(app_db) for _ in range(1)]
    servers.says[gone] = WELL
    watching = watcher(app_db, servers)  # 3 places on the main server
    await watching.look(NOW)
    del servers.says[gone]
    await minutes(watching, 14, 17)
    assert await where(app_db, old, middle, new, free) == ["main", "main", gone, gone]
    main = await one(app_db, "main")
    assert (main["used"], main["most"], (await one(app_db, gone))["used"]) == (3, 3, 2)
    assert await app_db["server_orders"].count_documents({}) == 0
    await app_db["stores"].update_one({"_id": here[0]}, {"$set": {"closed_for": ["owner"]}})
    await minutes(watching, 18, 18)
    assert await where(app_db, new, free) == ["main", gone]


async def test_one_that_comes_back(app_db: Database, servers: Servers) -> None:
    gone = await add(app_db, most=5)
    mine = [await on(app_db, gone, paid) for paid in (4, 3, 2, 1)]
    servers.says[gone] = WELL
    watching = watcher(app_db, servers)
    await watching.look(NOW)
    del servers.says[gone]
    await minutes(watching, 1, 20)
    servers.says[gone] = WELL
    await minutes(watching, 21, 25)
    found = await one(app_db, gone)
    assert (found["state"], found["used"]) == ("ready", 1) and "trouble" not in found
    # What has moved stays where it is now, and what could not move goes on there.
    assert await where(app_db, *mine) == ["main", "main", "main", gone]
    assert await app_db["places"].count_documents({}) == 4


async def test_it_answers_just_before_its_stores_move(app_db: Database) -> None:
    """Another worker has seen it in the meantime. Then nothing moves."""
    gone, places = await add(app_db, most=5), PlaceData(app_db)
    mine = await on(app_db, gone, 1)
    late = NOW + timedelta(minutes=16)
    since = late - timedelta(minutes=15)
    for changes in ({"trouble": "silent", "seen_at": late}, {"trouble": "memory", "seen_at": NOW}):
        await app_db["servers"].update_one({"_id": gone}, {"$set": changes})
        assert await places.leave_lost(gone, 3, late, since) == (0, 0)
        assert (await one(app_db, gone))["state"] == "ready"
    assert await where(app_db, mine) == [gone]
    await app_db["servers"].update_one({"_id": gone}, {"$set": {"trouble": "silent"}})
    assert await places.leave_lost(gone, 3, late, since) == (1, 0)


async def test_one_that_is_being_emptied_stays_so(app_db: Database, servers: Servers) -> None:
    gone = await add(app_db, most=5)
    mine = await on(app_db, gone, 1)
    await app_db["servers"].update_one({"_id": gone}, {"$set": {"state": "draining"}})
    servers.says[gone] = WELL
    watching = watcher(app_db, servers)
    await watching.look(NOW)
    del servers.says[gone]
    await minutes(watching, 1, 16)
    assert await where(app_db, mine) == ["main"]
    servers.says[gone] = WELL
    await minutes(watching, 17, 17)
    assert (await one(app_db, gone))["state"] == "draining"


async def test_when_we_were_away_ourselves(app_db: Database, servers: Servers) -> None:
    """Nothing moves before we have looked for 15 minutes in vain."""
    other = await add(app_db, most=5)
    mine = await on(app_db, other, 1)
    back = NOW + timedelta(days=1)
    watching = watcher(app_db, servers, since=back)
    await watching.look(back)
    await watching.look(back + timedelta(minutes=15))
    assert await where(app_db, mine) == [other]
    await watching.look(back + timedelta(minutes=16))
    assert await where(app_db, mine) == ["main"]


async def test_the_main_server_never_moves(app_db: Database, servers: Servers) -> None:
    """Store Builder itself is there. If only its Runner is silent, the stores wait for it."""
    other = await add(app_db, most=5)
    servers.says[other] = WELL
    watching = watcher(app_db, servers)
    await watching.look(NOW)
    mine = await online(app_db)
    await PlaceData(app_db).begin(3, NOW)
    del servers.says["main"]
    await minutes(watching, 2, 30)
    assert await where(app_db, mine) == ["main"]
    assert (await one(app_db, "main"))["state"] == "ready"


async def test_a_store_that_is_only_tested_there_is_left(
    app_db: Database, servers: Servers
) -> None:
    gone = await add(app_db, most=5)
    place = {"_id": uuid4(), "server_id": gone, "state": "kept", "at": NOW}
    await app_db["places"].insert_one({**place, "kept_until": NOW + timedelta(hours=2)})
    servers.says[gone] = WELL
    watching = watcher(app_db, servers)
    await watching.look(NOW)
    del servers.says[gone]
    await minutes(watching, 1, 16)
    assert await where(app_db, place["_id"]) == [gone]


def test_shoppers_only_ever_see_one(
    hosted: Shop, shops: TestClient, store: FakeStore, second: Second
) -> None:
    """With real connections: it opens on the main server, and the old one is let go."""
    assert publish(hosted, made(hosted))["status"] == "succeeded"
    assert (second.store.open_now, store.open_now) == (1, 0)
    mine = own_store(hosted)["_id"]

    async def turn(state: str, most: int) -> None:
        await hosted.db["servers"].update_one({"_id": second.id}, {"$set": {"state": state}})
        await hosted.db["servers"].update_one({"_id": "main"}, {"$inc": {"most": most}})

    def listed() -> list[bool]:
        return [one["server_lost"] for one in hosted.client.get("/api/v1/workspaces").json()]

    assert view(hosted)["server_lost"] is False and listed() == [False]
    hosted.call(turn, "lost", 0)
    assert view(hosted)["server_lost"] is True
    assert listed() == [True]

    async def move() -> None:
        change = {"$set": {"server_id": "main"}}
        await hosted.db["places"].update_one({"_id": mine}, change)

    hosted.call(move)
    until(lambda: (second.store.open_now, store.open_now) == (0, 1))
    until(lambda: open_page(shops, host_of(hosted), "/products").status_code == 200)
    hosted.call(turn, "ready", 0)  # it comes back, and knows nothing of the store
    assert (second.store.open_now, store.open_now) == (0, 1)
    assert view(hosted)["server_lost"] is False
