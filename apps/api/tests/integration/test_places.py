"""Each store has one place on one server, and never more than there are (010, FR-905 to FR-907)."""

import asyncio
import random
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from store_builder.core.database import Database, NoRoom, PlaceData
from tests.security.test_store_isolation import EXAMPLES

NOW = datetime(2027, 1, 1, tzinfo=UTC)
LATER = NOW + timedelta(minutes=30)


async def add(db: Database, *, most: int = 2, used: int = 0, **more: Any) -> UUID:
    """A second server that was looked at just now."""
    name = uuid4()
    record = {"_id": name, "state": "ready", "most": most, "used": used, "created_at": NOW}
    await db["servers"].insert_one({**record, "seen_at": NOW, **more})
    await look(db, name)
    return name


async def look(db: Database, name: Any, at: datetime = NOW, **more: int) -> None:
    numbers = {"memory": 40, "disk": 40, "load": 1, "open": 1, **more}
    ends = datetime.now(UTC) + timedelta(days=30)
    record = {"_id": uuid4(), "server_id": name, "at": at, "delete_at": ends, **numbers}
    await db["server_looks"].insert_one(record)


async def online(db: Database, **store: Any) -> UUID:
    """A store that is online on the main server, as before there were places."""
    name = uuid4()
    example = {**EXAMPLES["deployments"], "status": "live", "provider": "server"}
    example["job_id"] = uuid4()
    await db["deployments"].insert_one({"_id": uuid4(), "store_id": name, **example})
    record = {"_id": name, "workspace_id": uuid4(), "status": "live", "created_at": NOW}
    record |= {"public_id": uuid4().hex, "public_access": True}
    await db["stores"].insert_one({**record, **store})
    return name


async def check(db: Database) -> dict[Any, int]:
    """The number in each server is always the number of its places."""
    used = {one["_id"]: one["used"] for one in await db["servers"].find().to_list()}
    for name, number in used.items():
        assert await db["places"].count_documents({"server_id": name}) == number
    return used


async def test_twenty_at_once_for_one_place(app_db: Database) -> None:
    places = PlaceData(app_db)
    await places.begin(1, NOW)

    async def keep() -> bool:
        try:
            return await places.keep(uuid4(), NOW) == "main"
        except NoRoom:
            return False

    assert sum(await asyncio.gather(*(keep() for _ in range(20)))) == 1
    assert await check(app_db) == {"main": 1}


async def test_one_store_asks_many_times_at_once(app_db: Database) -> None:
    places, store = PlaceData(app_db), uuid4()
    await places.begin(3, NOW)
    second = await add(app_db)
    found = await asyncio.gather(*(places.keep(store, NOW) for _ in range(8)))
    assert set(found) == {"main"}
    assert await check(app_db) == {"main": 1, second: 0}


async def test_a_full_server_and_then_the_next(app_db: Database) -> None:
    places = PlaceData(app_db)
    await places.begin(1, NOW)
    second = await add(app_db, most=2)
    assert [await places.keep(uuid4(), NOW) for _ in range(3)] == ["main", second, second]
    with pytest.raises(NoRoom):
        await places.keep(uuid4(), NOW)
    assert await check(app_db) == {"main": 1, second: 2}


async def test_a_sick_server_gets_nothing(app_db: Database) -> None:
    places = PlaceData(app_db)
    await add(app_db, trouble="disk")
    await add(app_db, state="draining")
    await add(app_db, seen_at=NOW - timedelta(minutes=6))
    crowded = await add(app_db)
    await look(app_db, crowded, NOW + timedelta(seconds=1), memory=81)  # the newest look counts
    with pytest.raises(NoRoom):
        await places.keep(uuid4(), NOW)
    await look(app_db, crowded, NOW + timedelta(seconds=2), memory=60)
    assert await places.keep(uuid4(), NOW) == crowded


async def test_a_kept_place_ends_by_itself(app_db: Database) -> None:
    places, first, second = PlaceData(app_db), uuid4(), uuid4()
    await places.begin(1, NOW)
    await places.keep(first, NOW)
    with pytest.raises(NoRoom):
        await places.keep(second, LATER - timedelta(seconds=1))
    assert await places.keep(second, LATER) == "main"  # nobody had to clean up before
    assert await places.of(first) is None and await check(app_db) == {"main": 1}
    assert await places.use(first) is False  # too late, somebody else has it


async def test_a_used_place_stays(app_db: Database) -> None:
    places, store = PlaceData(app_db), uuid4()
    await places.begin(1, NOW)
    await places.keep(store, NOW)
    assert await places.use(store) is True and await places.use(store) is True
    much_later = NOW + timedelta(days=300)
    with pytest.raises(NoRoom):
        await places.keep(uuid4(), much_later)
    # A new version is tested where the old one runs, also if that server gets nothing new.
    await app_db["servers"].update_one({"_id": "main"}, {"$set": {"state": "draining"}})
    assert await places.keep(store, much_later) == "main"
    assert (await places.of(store) or {})["state"] == "used"
    assert await check(app_db) == {"main": 1}


async def test_a_kept_place_leaves_a_server_that_became_sick(app_db: Database) -> None:
    places, store = PlaceData(app_db), uuid4()
    await places.begin(1, NOW)
    second = await add(app_db)
    assert await places.keep(store, NOW) == "main"
    await app_db["servers"].update_one({"_id": "main"}, {"$set": {"trouble": "disk"}})
    assert await places.keep(store, NOW) == second
    assert await check(app_db) == {"main": 0, second: 1}


async def test_asking_again_keeps_the_last_place(app_db: Database) -> None:
    places, store = PlaceData(app_db), uuid4()
    await places.begin(1, NOW)
    await places.keep(store, NOW)
    assert await places.keep(store, NOW + timedelta(minutes=20)) == "main"
    assert (await places.of(store) or {})["kept_until"] == NOW + timedelta(minutes=50)


async def test_giving_back_is_safe_to_repeat(app_db: Database) -> None:
    places, store = PlaceData(app_db), uuid4()
    await places.begin(1, NOW)
    await places.keep(store, NOW)
    await asyncio.gather(*(places.free(store) for _ in range(5)))
    assert await check(app_db) == {"main": 0}
    assert await places.keep(uuid4(), NOW) == "main"


async def test_the_stores_of_today(app_db: Database) -> None:
    """What is online already gets its place, and what is closed has none."""
    places = PlaceData(app_db)
    shops = {await online(app_db), await online(app_db)}
    closed = await online(app_db, closed_for=["owner"])
    for _ in range(2):  # at every start of the program
        await places.begin(3, NOW)
        assert await check(app_db) == {"main": 2}
        assert {one["_id"] for one in await app_db["places"].find().to_list()} == shops
    # The version before ran for a while: one store was closed, and another one opened.
    await app_db["stores"].update_one({"_id": min(shops)}, {"$set": {"closed_for": ["owner"]}})
    await app_db["stores"].update_one({"_id": closed}, {"$unset": {"closed_for": 1}})
    await places.begin(3, NOW)
    assert await places.of(min(shops)) is None and await places.of(closed) is not None
    assert await check(app_db) == {"main": 2}


async def test_fewer_places_close_no_store(app_db: Database) -> None:
    places = PlaceData(app_db)
    for _ in range(3):
        await online(app_db)
    await places.begin(2, NOW)
    assert await check(app_db) == {"main": 3}
    with pytest.raises(NoRoom):
        await places.keep(uuid4(), NOW)


async def test_starting_leaves_other_servers_and_kept_places_alone(app_db: Database) -> None:
    places, coming = PlaceData(app_db), uuid4()
    second, shop = await add(app_db), await online(app_db)
    there = {"_id": shop, "server_id": second, "state": "used", "at": NOW}
    await app_db["places"].insert_one(there)
    await app_db["servers"].update_one({"_id": second}, {"$set": {"used": 1}})
    await places.begin(2, NOW)
    await places.keep(coming, NOW)
    await asyncio.gather(*(places.begin(2, NOW) for _ in range(3)))  # API and worker together
    assert await check(app_db) == {"main": 1, second: 1}
    assert (await places.of(shop) or {})["server_id"] == second


async def test_two_hundred_random_steps(app_db: Database) -> None:
    """Never more than there is, and the numbers always fit."""
    chance, places = random.Random(7), PlaceData(app_db)  # noqa: S311
    await places.begin(2, NOW)
    second, stores = await add(app_db, most=3), [uuid4() for _ in range(9)]
    now = NOW

    async def step(store: UUID, what: str) -> None:
        try:
            if what == "keep":
                await places.keep(store, now)
            elif what == "use":
                await places.use(store)
            else:
                await places.free(store)
        except NoRoom:
            pass

    for _ in range(40):
        now += timedelta(minutes=chance.randint(0, 12))
        await app_db["servers"].update_one({"_id": second}, {"$set": {"seen_at": now}})
        whats = chance.choices(["keep", "use", "free"], [5, 2, 2], k=5)
        await asyncio.gather(*(step(chance.choice(stores), what) for what in whats))
        used = await check(app_db)
        assert used["main"] <= 2 and used[second] <= 3
