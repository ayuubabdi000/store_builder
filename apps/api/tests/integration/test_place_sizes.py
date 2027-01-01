"""A store with reserved power takes several places, and what was sold is never sold twice
(015, FR-1409, FR-1416, SC-1405)."""

import asyncio
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from store_builder.core.database import Database, NoRoom, PlaceData
from store_builder.hosting.capacity import leaves_enough, reserved_in
from tests.integration.test_lost_server import on, where
from tests.integration.test_places import NOW, add, online

SOON = NOW + timedelta(minutes=1)


async def set_copies(db: Database, copies: int = 3) -> None:
    record = {"_id": "traffic", "copies": copies, "changed_at": NOW}
    await db["traffic_settings"].replace_one({"_id": "traffic"}, record, upsert=True)


async def owner_of(db: Database, store: UUID) -> UUID:
    record = await db["stores"].find_one({"_id": store})
    assert record
    workspace = await db["workspaces"].find_one({"_id": record["workspace_id"]})
    assert workspace
    return UUID(str(workspace["owner_id"]))


async def sell(db: Database, store: UUID, reserved: int = 1, *, chosen: bool = True) -> None:
    """The plan of its owner has reserved power."""
    owner = await owner_of(db, store)
    await db["users"].update_one({"_id": owner}, {"$set": {"plan.reserved": reserved}})
    if chosen:
        await db["stores"].update_one({"_id": store}, {"$set": {"reserved_at": NOW}})


async def size_of(db: Database, store: UUID) -> int:
    place = await db["places"].find_one({"_id": store})
    assert place
    return int(place.get("size", 1))


async def check(db: Database) -> dict[Any, int]:
    """The number in each server is the sum of the copies there, also of those that come."""
    used = {}
    for server in await db["servers"].find().to_list():
        name, count = server["_id"], 0
        for one in await db["places"].find().to_list():
            count += one.get("size", 1) if one["server_id"] == name else 0
            move = one.get("moving")
            count += move["size"] if move and move["server_id"] == name else 0
        assert server["used"] == count <= server["most"]
        used[name] = count
    return used


@pytest.mark.parametrize(
    ("spare", "size", "sold", "fits"),
    [
        ({"a": 6}, 1, 1, True),  # 5 are left, and 3 of them are for the one that was sold
        ({"a": 3}, 1, 1, False),
        ({"a": 4}, 1, 1, True),
        ({"a": 3, "b": 3}, 1, 1, True),
        ({"a": 3, "b": 3}, 1, 2, False),
        ({"a": 2}, 1, 1, True),  # it is too little already, and does not get less
        ({"a": 6}, 3, 1, True),
    ],
)
def test_what_was_sold_stays_free(spare: dict, size: int, sold: int, fits: bool) -> None:
    assert leaves_enough(spare, "a", size, 3, sold) is fits


def test_who_bought_it_may_take_the_last_one() -> None:
    """Otherwise it would be kept for everybody, and nobody would ever get it."""
    assert not leaves_enough({"a": 3}, "a", 2, 3, sold=5)
    assert leaves_enough({"a": 3}, "a", 2, 3, sold=5, due=True)
    assert leaves_enough({"a": 6}, "a", 3, 3, sold=1, due=True)


def test_an_earlier_plan_counts_until_its_end() -> None:
    plan: dict[str, Any] = {"reserved": 1, "before": {"reserved": 2, "until": SOON}}
    assert (reserved_in(plan, NOW), reserved_in(plan, SOON)) == (2, 1)
    assert reserved_in({}, NOW) == 0 and reserved_in({"before": {"until": SOON}}, NOW) == 0


async def test_more_and_fewer_on_the_same_server(app_db: Database) -> None:
    places, store = PlaceData(app_db), await on(app_db, await main(app_db, 6), 1)
    assert await places.settle(6, NOW) == (0, 0)  # without a number, nothing is reserved
    await sell(app_db, store)
    assert await places.settle(6, NOW) == (0, 0) and await size_of(app_db, store) == 1
    await set_copies(app_db)
    assert await places.settle(6, NOW) == (1, 0)
    assert await size_of(app_db, store) == 3 and await check(app_db) == {"main": 3}
    # Another number, and then a smaller plan.
    await set_copies(app_db, 5)
    assert await places.settle(6, NOW) == (1, 0) and await check(app_db) == {"main": 5}
    await sell(app_db, store, 0)
    assert await places.settle(6, NOW) == (1, 0) and await check(app_db) == {"main": 1}
    assert await places.settle(6, NOW) == (0, 0)


async def main(db: Database, most: int) -> str:
    await PlaceData(db).begin(most, NOW)
    return "main"


async def test_the_first_chosen_stores_keep_it_with_a_smaller_plan(app_db: Database) -> None:
    await main(app_db, 9)
    await set_copies(app_db)
    first, second = await on(app_db, "main", 1), await on(app_db, "main", 1)
    record = await app_db["stores"].find_one({"_id": second})
    assert record
    same = {"$set": {"owner_id": await owner_of(app_db, first)}}
    await app_db["workspaces"].update_one({"_id": record["workspace_id"]}, same)
    await sell(app_db, first, 2)
    await app_db["stores"].update_one({"_id": second}, {"$set": {"reserved_at": SOON}})
    places = PlaceData(app_db)
    assert await places.settle(9, NOW) == (2, 0) and await check(app_db) == {"main": 6}
    await sell(app_db, first, 1)
    assert await places.settle(9, NOW) == (1, 0)
    assert (await size_of(app_db, first), await size_of(app_db, second)) == (3, 1)


async def test_a_full_server_and_one_with_room(app_db: Database) -> None:
    """It moves as a whole, counts on both meanwhile, and is never in between."""
    places = PlaceData(app_db)
    store = await on(app_db, await main(app_db, 2), 1)
    other = await add(app_db, most=4)
    await sell(app_db, store)
    await set_copies(app_db)
    assert await places.settle(2, NOW) == (1, 0)
    [place] = await app_db["places"].find().to_list()
    assert place["server_id"] == "main" and "size" not in place
    assert place["moving"] == {"server_id": other, "size": 3, "until": NOW + timedelta(minutes=10)}
    assert await check(app_db) == {"main": 1, other: 3}
    assert await places.settle(2, SOON) == (0, 0)  # one thing at a time
    await places.has_moved(store, "main", SOON)  # not where it goes, so this means nothing
    assert await where(app_db, store) == ["main"]
    await places.has_moved(store, other, SOON)
    await places.has_moved(store, other, SOON)
    assert await where(app_db, store) == [other] and await size_of(app_db, store) == 3
    assert await check(app_db) == {"main": 0, other: 3}


async def test_a_move_that_takes_too_long_is_given_up(app_db: Database) -> None:
    places = PlaceData(app_db)
    store = await on(app_db, await main(app_db, 2), 1)
    other = await add(app_db, most=4)
    assert await places.move(store, other, NOW)
    assert not await places.move(store, other, NOW)
    assert await check(app_db) == {"main": 1, other: 1}
    await places.begin(2, NOW + timedelta(minutes=9))
    assert await check(app_db) == {"main": 1, other: 1}
    await places.begin(2, NOW + timedelta(minutes=10))
    assert await check(app_db) == {"main": 1, other: 0}
    await places.has_moved(store, other, NOW + timedelta(minutes=10))
    assert await where(app_db, store) == ["main"]


async def test_only_one_store_is_on_the_move(app_db: Database) -> None:
    places = PlaceData(app_db)
    await main(app_db, 5)
    stores = [await on(app_db, "main") for _ in range(4)]
    other = await add(app_db, most=5)
    found = await asyncio.gather(*(places.move(one, other, NOW) for one in stores))
    assert sum(found) == 1 and await check(app_db) == {"main": 4, other: 1}


async def test_twenty_at_once_for_the_last_reserved_place(app_db: Database) -> None:
    """Exactly one gets it. Nobody gets a part of it, although one place is left (SC-1405)."""
    places = PlaceData(app_db)
    await main(app_db, 23)
    stores = [await on(app_db, "main", 1) for _ in range(20)]
    await set_copies(app_db)
    for one in stores:
        await sell(app_db, one)
    found = await asyncio.gather(*(places.settle_one(one, NOW) for one in stores))
    assert sorted(found) == ["changed"] + ["no_room"] * 19
    assert await check(app_db) == {"main": 22}
    assert sorted([await size_of(app_db, one) for one in stores]) == [1] * 19 + [3]


async def test_a_new_store_does_not_take_what_was_sold(app_db: Database) -> None:
    places = PlaceData(app_db)
    store = await on(app_db, await main(app_db, 5), 1)
    await set_copies(app_db)
    assert await places.room_to_reserve(NOW, 5)
    await sell(app_db, store, chosen=False)  # paid, and not chosen yet
    assert not await places.room_to_reserve(NOW, 5)
    assert await places.keep(uuid4(), NOW) == "main"  # 3 are left, just enough
    with pytest.raises(NoRoom):
        await places.keep(uuid4(), NOW)
    assert await places.missing(NOW) == 0
    assert await places.missing(NOW, account_id=await owner_of(app_db, store)) == -3
    await app_db["stores"].update_one({"_id": store}, {"$set": {"reserved_at": NOW}})
    assert await places.settle(5, NOW) == (1, 0)
    assert await check(app_db) == {"main": 4}


async def test_without_a_number_nothing_is_sold(app_db: Database) -> None:
    await main(app_db, 50)
    assert not await PlaceData(app_db).room_to_reserve(NOW, 50)


async def test_less_power_is_better_than_none(app_db: Database) -> None:
    """It goes online with one copy, and gets the others as soon as there is room."""
    places = PlaceData(app_db)
    store = await on(app_db, await main(app_db, 2), 1)
    await sell(app_db, store)
    await set_copies(app_db)
    await places.free(store)
    assert await places.keep(store, NOW) == "main" and await size_of(app_db, store) == 1
    await places.use(store)
    assert await places.settle(2, NOW) == (0, 1)
    assert await places.settle(4, NOW) == (1, 0) and await size_of(app_db, store) == 3


async def test_it_goes_online_with_all_copies(app_db: Database) -> None:
    places = PlaceData(app_db)
    store = await on(app_db, await main(app_db, 3), 1)
    await sell(app_db, store)
    await set_copies(app_db)
    await places.free(store)
    await places.keep(store, NOW)
    assert await size_of(app_db, store) == 3 and await check(app_db) == {"main": 3}
    await places.free(store)
    assert await check(app_db) == {"main": 0}


async def test_another_number_has_to_fit(app_db: Database) -> None:
    places = PlaceData(app_db)
    store = await on(app_db, await main(app_db, 6), 1)
    await on(app_db, "main", 1)
    assert await places.set_copies(3, NOW, 6)
    await sell(app_db, store)
    await places.settle(6, NOW)
    assert await check(app_db) == {"main": 4}
    assert not await places.set_copies(6, NOW, 6)  # one place belongs to another store
    assert (await places.power(NOW)).copies == 3
    assert await places.set_copies(5, NOW, 6) and await places.settle(6, NOW) == (1, 0)
    assert await check(app_db) == {"main": 6}


async def test_reserved_stores_leave_a_lost_server_first(app_db: Database) -> None:
    places = PlaceData(app_db)
    await main(app_db, 4)
    await set_copies(app_db)
    gone = await add(app_db, most=9)
    old, bought, more = [await on(app_db, gone, paid) for paid in (90, 1, 30)]
    await sell(app_db, bought)
    assert await places.settle(4, NOW) == (1, 0)
    silent = {"trouble": "silent", "seen_at": NOW - timedelta(minutes=20)}
    await app_db["servers"].update_one({"_id": gone}, {"$set": silent})
    moved = await places.leave_lost(gone, 4, NOW, NOW - timedelta(minutes=15))
    assert moved == (2, 1)
    assert await where(app_db, bought, old, more) == ["main", "main", gone]
    assert await size_of(app_db, bought) == 3 and await check(app_db) == {"main": 4, gone: 1}


async def test_a_server_that_is_lost_while_a_store_moves_there(app_db: Database) -> None:
    places = PlaceData(app_db)
    store = await on(app_db, await main(app_db, 2))
    gone = await add(app_db, most=4)
    assert await places.move(store, gone, NOW)
    silent = {"trouble": "silent", "seen_at": NOW - timedelta(minutes=20)}
    await app_db["servers"].update_one({"_id": gone}, {"$set": silent})
    await places.leave_lost(gone, 2, NOW, NOW - timedelta(minutes=15))
    assert await where(app_db, store) == ["main"] and await check(app_db) == {"main": 1, gone: 0}


async def test_a_store_on_the_move_leaves_a_lost_server(app_db: Database) -> None:
    places = PlaceData(app_db)
    await main(app_db, 1)
    await online(app_db)
    await places.begin(1, NOW)
    gone, other = await add(app_db, most=4), await add(app_db, most=4)
    store = await on(app_db, gone)
    assert await places.move(store, other, NOW)
    silent = {"trouble": "silent", "seen_at": NOW - timedelta(minutes=20)}
    await app_db["servers"].update_one({"_id": gone}, {"$set": silent})
    assert await places.leave_lost(gone, 1, NOW, NOW - timedelta(minutes=15)) == (1, 0)
    assert await where(app_db, store) == [other]
    assert await check(app_db) == {"main": 1, gone: 0, other: 1}
