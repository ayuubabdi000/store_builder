"""A store moves away from a server that is too full, and the operator reads it once (015, R8,
FR-1409, FR-1410)."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from store_builder.core.database import (
    AccessData,
    Database,
    PlaceData,
    RequestData,
    ServerData,
)
from store_builder.hosting.moving import Mover, is_busy
from tests.integration.test_lost_server import on, where
from tests.integration.test_place_sizes import sell, set_copies
from tests.integration.test_places import NOW, add, look

BOSS = "operator@example.com"
OLD = NOW - timedelta(hours=3)


def at(minute: int) -> datetime:
    return NOW + timedelta(minutes=minute)


@pytest.fixture
async def mover(app_db: Database) -> Mover:
    boss = {"_id": uuid4(), "email": BOSS, "password_hash": "x" * 20, "created_at": NOW}
    await app_db["users"].insert_one(boss)
    await PlaceData(app_db).begin(6, NOW)
    data = (ServerData(app_db), PlaceData(app_db), AccessData(app_db), RequestData(app_db))
    return Mover(*data, most=6, operator=BOSS)


async def works(db: Database, loads: dict[Any, int], first: int = 0, last: int = 10) -> None:
    for minute in range(first, last + 1):
        for name, load in loads.items():
            await look(db, name, at(minute), load=load)
            await db["servers"].update_one({"_id": name}, {"$set": {"seen_at": at(minute)}})


async def visited(db: Database, store: UUID, made_ms: int, minute: int = 5) -> None:
    record = {"_id": uuid4(), "store_id": store, "minute": at(minute), "at": at(minute)}
    await db["store_loads"].insert_one({**record, "pages": 9, "kept": 0, "made_ms": made_ms})


async def busy_main(db: Database, **more: Any) -> tuple[UUID, UUID]:
    """Two stores on the main server. The second one has the most visitors."""
    small, famous = await on(db, "main"), await on(db, "main", 1)
    await db["places"].update_many({}, {"$set": {"at": OLD}})
    await visited(db, small, 100)
    await visited(db, famous, 30_000)
    return small, famous


async def told(db: Database) -> list[str]:
    found = await db["messages"].find({"email": BOSS}).sort("created_at", 1).to_list()
    return [one["kind"] for one in found]


@pytest.mark.parametrize(
    ("work", "busy"),
    [([90] * 10, True), ([90] * 7, False), ([90] * 9 + [69], False), ([70] * 8, True)],
)
def test_when_a_server_is_too_full(work: list[int], busy: bool) -> None:
    assert is_busy(work) is busy


async def test_the_busiest_store_moves(app_db: Database, mover: Mover) -> None:
    small, famous = await busy_main(app_db)
    near, roomy = await add(app_db, most=2), await add(app_db, most=5)
    await works(app_db, {"main": 85, near: 10, roomy: 10})
    await mover.look(at(10))
    places = PlaceData(app_db)
    place = await places.of(famous)
    assert place and place["moving"]["server_id"] == roomy
    assert await where(app_db, small, famous) == ["main", "main"]  # until it is ready there
    await places.has_moved(famous, roomy, at(11))
    await works(app_db, {"main": 85, near: 10, roomy: 10}, 11, 12)
    await mover.look(at(12))  # whether that was enough is only known later
    assert await app_db["places"].count_documents({"moving": {"$exists": True}}) == 0
    assert await told(app_db) == ["server_busy"]


async def test_nobody_is_moved_for_a_short_rush(app_db: Database, mover: Mover) -> None:
    await busy_main(app_db)
    await works(app_db, {"main": 95, await add(app_db, most=5): 10}, 4, 10)
    await mover.look(at(10))
    assert await app_db["places"].count_documents({"moving": {"$exists": True}}) == 0
    assert await told(app_db) == []


async def test_a_reserved_store_never_moves_for_others(app_db: Database, mover: Mover) -> None:
    small, famous = await busy_main(app_db)
    await set_copies(app_db, 2)
    await sell(app_db, famous)
    await mover.look(NOW)  # it gets its copies
    await app_db["places"].update_many({}, {"$set": {"at": OLD}})
    await works(app_db, {"main": 85, await add(app_db, most=5): 10})
    await mover.look(at(10))
    places = PlaceData(app_db)
    reserved, other = await places.of(famous), await places.of(small)
    assert reserved and reserved["size"] == 2 and "moving" not in reserved
    assert other and "moving" in other


@pytest.mark.parametrize("why", ["none", "busy", "full", "sick", "another's", "silent"])
async def test_no_server_has_room(app_db: Database, mover: Mover, why: str) -> None:
    """Nothing moves, and the operator reads it once until the server is calm again."""
    _, famous = await busy_main(app_db)
    if why != "none":
        other, famous_one = await add(app_db, most=3, used=3 if why == "full" else 0), uuid4()
        given = {"_id": uuid4(), "store_id": famous_one, "state": "given", "server_id": other}
        given |= {"until": NOW + timedelta(days=90), "created_at": NOW, "updated_at": NOW}
        await app_db["server_requests"].insert_one(given)
        if why == "full":
            for _ in range(3):
                await on(app_db, other)
            await app_db["places"].update_many({}, {"$set": {"at": OLD}})
        await works(app_db, {other: 69 if why == "busy" else 10}, 0, 1 if why == "silent" else 10)
        sick = {"sick": {"trouble": "memory"}, "another's": {"only_for": famous_one}}.get(why)
        if sick:
            await app_db["servers"].update_one({"_id": other}, {"$set": sick})
    await works(app_db, {"main": 85})
    for minute in (10, 11, 12):
        await mover.look(at(minute))
        await works(app_db, {"main": 85}, minute + 1, minute + 1)
    assert await where(app_db, famous) == ["main"]
    assert await app_db["places"].count_documents({"moving": {"$exists": True}}) == 0
    assert sorted(await told(app_db)) == ["server_busy", "servers_full"]
    await works(app_db, {"main": 30}, 14, 14)
    await mover.look(at(14))
    main = await app_db["servers"].find_one({"_id": "main"})
    assert main and "told_busy" not in main and "told_full" not in main


async def test_a_store_does_not_move_again_soon(app_db: Database, mover: Mover) -> None:
    small, famous = await busy_main(app_db)
    await app_db["places"].update_many({}, {"$set": {"at": NOW - timedelta(minutes=59)}})
    await works(app_db, {"main": 85, await add(app_db, most=5): 10}, 0, 0)
    await app_db["places"].update_many({}, {"$set": {"at": at(0)}})
    await works(app_db, {"main": 85}, 1, 10)
    await mover.look(at(10))
    assert await where(app_db, small, famous) == ["main", "main"]
    assert await app_db["places"].count_documents({"moving": {"$exists": True}}) == 0
