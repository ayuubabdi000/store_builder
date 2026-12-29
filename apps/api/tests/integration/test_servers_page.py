"""The page "Servers" of the operator: servers, places, money, costs, orders, and who waits
(010, FR-924 to FR-926). What others get is in tests/security/test_operator_privacy.py."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from store_builder.core.database import Database, HostingData, NoRoom, PlaceData
from tests.filled import Owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_places import add, look

NOW = datetime.now(UTC).replace(microsecond=0)
THIS_MONTH = NOW.replace(day=1, hour=0, minute=0, second=0)


def page(inside: Owner) -> dict[str, Any]:
    answer = inside.client.get(f"{OP}/servers")
    assert answer.status_code == 200, answer.text
    found: dict[str, Any] = answer.json()
    return found


def when(text: str) -> datetime:
    return datetime.fromisoformat(text)


# Servers and places


async def two_servers(db: Database) -> UUID:
    await PlaceData(db).begin(6, NOW)
    paid = NOW + timedelta(days=20)
    more = {"name": "Second", "address": "203.0.113.20:8443", "monthly": 2_099, "paid_until": paid}
    second = await add(db, most=3, trouble="memory", **more)
    seen = {"$set": {"seen_at": NOW}}
    await db["servers"].update_one({"_id": second}, seen)
    await db["server_looks"].delete_many({})  # add() leaves one of the year 2027
    await look(db, second, NOW - timedelta(minutes=1), memory=20)
    await look(db, second, NOW, memory=85, disk=31, load=12)
    for server, state in (("main", "used"), (second, "used"), (second, "kept")):
        place = {"_id": uuid4(), "server_id": server, "state": state, "at": NOW}
        await db["places"].insert_one(place)
        await db["servers"].update_one({"_id": server}, {"$inc": {"used": 1}})
    return second


def test_each_server_with_its_places_and_use(inside: Owner) -> None:
    second = inside.call(two_servers, inside.db)
    main, other = page(inside)["servers"]  # the main one first
    assert (main["id"], main["state"], main["used"], main["most"]) == ("main", "ready", 1, 6)
    assert main["trouble"] is None and main["monthly"] is None and main["memory"] is None
    assert (other["id"], other["name"]) == (str(second), "Second")
    assert (main["address"], other["address"]) == (None, "203.0.113.20:8443")
    assert (other["used"], other["most"], other["trouble"]) == (2, 3, "memory")
    # The newest look, and never an older one.
    assert (other["memory"], other["disk"], other["load"]) == (85, 31, 12)
    assert when(other["seen_at"]) == NOW
    assert other["monthly"] == 2_099 and when(other["paid_until"]) == NOW + timedelta(days=20)


def test_a_server_that_failed_is_shown_and_an_ended_one_costs_nothing(inside: Owner) -> None:
    inside.call(two_servers, inside.db)
    inside.call(broken_and_ended, inside.db)
    seen = page(inside)
    states = {one["name"]: (one["state"], one["trouble"]) for one in seen["servers"][1:]}
    assert states["Third"] == ("broken", "test") and states["Old"] == ("ended", None)
    assert seen["costs"]["each_month"] == 2_099 + 1_000  # a broken one is still paid for


async def broken_and_ended(db: Database) -> None:
    await add(db, name="Third", state="broken", trouble="test", monthly=1_000)
    await add(db, name="Old", state="ended", monthly=5_000)


# Money


async def fill_book(db: Database) -> None:
    """By hand: 60.00 + 30.00 came in, 25.00 was spent, 5.00 went back, and 12.00 is reserved."""
    data, before = HostingData(db), THIS_MONTH - timedelta(days=1)
    await data.change(before, "in:1", lambda book: book.earn(6_000, "in:1"))
    await data.change(NOW, "by_hand:1", lambda book: book.earn(3_000, "by_hand:1", by_hand=True))
    await data.change(before, "reserve:1", lambda book: book.reserve(3_000, "reserve:1"))
    await data.change(before, "spend:1", lambda book: book.spend(1_000, "spend:1", 3_000))
    await data.change(NOW, "spend:2", lambda book: book.spend(1_500, "spend:2", 2_000))
    await data.change(NOW, "free:1", lambda book: book.release(500, "free:1"))
    await data.change(NOW, "back:1", lambda book: book.back(500, "back:1"))
    await data.change(NOW, "reserve:2", lambda book: book.reserve(1_200, "reserve:2"))


def test_the_book(inside: Owner) -> None:
    inside.call(fill_book, inside.db)
    seen = page(inside)
    assert seen["money"] == {
        "came_in": 9_000, "spent": 2_500, "given_back": 500, "reserved": 1_200, "free": 4_800,
    }  # fmt: skip
    assert seen["costs"] == {"each_month": 0, "this_month": 1_500}


def test_the_sums_fit_together_also_below_nothing(inside: Owner) -> None:
    inside.call(fill_book, inside.db)
    inside.call(give_back, inside.db)
    money = page(inside)["money"]
    assert money["free"] == -1_200
    left = money["came_in"] - money["spent"] - money["given_back"]
    assert left == money["free"] + money["reserved"]


async def give_back(db: Database) -> None:
    await HostingData(db).change(NOW, "back:2", lambda book: book.back(6_000, "back:2"))


def test_more_entries_do_not_change_the_sums(inside: Owner) -> None:
    """The sums are of all entries, and not only of those on the page."""
    inside.call(many_entries, inside.db)
    seen = page(inside)
    assert len(seen["entries"]) == 50 and seen["money"]["came_in"] == 60


async def many_entries(db: Database) -> None:
    for number in range(60):
        key = f"in:{number}"
        await HostingData(db).change(NOW, key, lambda book, key=key: book.earn(1, key))


def test_nothing_yet(inside: Owner) -> None:
    seen = page(inside)
    nothing = dict.fromkeys(("came_in", "spent", "given_back", "reserved", "free"), 0)
    assert seen["money"] == nothing and seen["costs"] == {"each_month": 0, "this_month": 0}
    assert seen["orders"] == [] and seen["waiting"] == []


# An entry by hand


def test_an_entry_by_hand(inside: Owner) -> None:
    body = {"id": str(uuid4()), "amount": 2_500, "why": "Paid from my own pocket."}
    for _ in range(2):  # pressed twice, it counts once
        assert inside.post(f"{OP}/servers/money", body).status_code == 200
    seen = page(inside)
    assert seen["money"]["free"] == seen["money"]["came_in"] == 2_500
    [entry] = seen["entries"]
    assert (entry["what"], entry["why"], entry["by"]) == ("by_hand", body["why"], "operator")
    assert when(entry["at"]) >= NOW


@pytest.mark.parametrize(
    "wrong", [{"amount": 0}, {"amount": -5}, {"amount": 1.5}, {"why": ""}, {"id": "1"}, {"more": 1}]
)
def test_an_entry_that_makes_no_sense(inside: Owner, wrong: dict[str, Any]) -> None:
    body = {"id": str(uuid4()), "amount": 2_500, "why": "Paid from my own pocket."}
    assert inside.post(f"{OP}/servers/money", {**body, **wrong}).status_code == 422
    assert page(inside)["money"]["came_in"] == 0


# Orders, and who waits


async def orders(db: Database) -> None:
    def order(number: int, state: str, **more: Any) -> dict[str, Any]:
        at = NOW - timedelta(days=number)
        return {
            "_id": uuid4(), "kind": "buy", "state": state, "item_id": "example-kvm2-usd-1m",
            "price": 1_999, "needed": 2_099, "hostname": f"sb-invented{number}", "tries": 1,
            "created_at": at, "updated_at": at, **more,
        }  # fmt: skip

    why = "The answer was lost, and no new server was found."
    made = [
        order(3, "refused", why="The price was higher than allowed."),
        order(1, "unclear", open="buy", why=why, known=["17923"], claimed_until=NOW),
        order(2, "done", total=2_050, approved_by="operator", approved_at=NOW),
    ]
    await db["server_orders"].insert_many(made)


def test_orders_and_what_failed(inside: Owner) -> None:
    inside.call(orders, inside.db)
    seen = page(inside)["orders"]
    assert [one["state"] for one in seen] == ["unclear", "done", "refused"]  # the newest first
    assert "lost" in seen[0]["why"] and "higher" in seen[2]["why"]
    done = seen[1]
    assert (done["kind"], done["needed"], done["total"]) == ("buy", 2_099, 2_050)
    assert done["approved_by"] == "operator" and when(done["approved_at"]) == NOW
    assert seen[0]["total"] is None and seen[0]["approved_by"] is None
    # What only the program needs for repeating safely is no concern of the page.
    assert not {"known", "claimed_until", "tries", "open"} & set(seen[0])


def test_an_order_that_is_not_over_is_never_lost(inside: Owner) -> None:
    """However many newer ones there are."""
    inside.call(many_orders, inside.db)
    seen = page(inside)["orders"]
    assert seen[0]["state"] == "unclear" and len(seen) == 51


async def many_orders(db: Database) -> None:
    await orders(db)
    [old] = await db["server_orders"].find({"state": "done"}).to_list()
    newer = [{**old, "_id": uuid4(), "hostname": f"sb-newer{n}", "created_at": NOW + timedelta(n)}
             for n in range(60)]  # fmt: skip
    await db["server_orders"].insert_many(newer)


def test_who_waits_and_who_is_first(inside: Owner, owner: Owner) -> None:
    inside.call(waiting, inside.db, inside.id, owner.id)
    first, second = page(inside)["waiting"]
    assert (first["email"], first["paid"]) == ("amina@example.com", True)  # who paid comes first
    assert (second["email"], second["paid"]) == ("boss@example.com", False)
    assert when(first["at"]) == NOW


async def waiting(db: Database, early: UUID, paid: UUID) -> None:
    await db["waiting_owners"].insert_many(
        [
            {"_id": early, "at": NOW - timedelta(days=2), "paid": False},
            {"_id": paid, "at": NOW, "paid": True},
        ]
    )


# No new stores on a server, or again


def change(inside: Owner, server: Any, what: str) -> Any:
    return inside.post(f"{OP}/servers/{server}/{what}", {})


async def well(db: Database) -> UUID:
    """The main server is full, so the next store goes to the other one."""
    await PlaceData(db).begin(0, NOW)
    second = await add(db, most=3)
    await db["servers"].update_one({"_id": second}, {"$set": {"seen_at": NOW}})
    return second


async def keep(db: Database) -> Any:
    try:
        return await PlaceData(db).keep(uuid4(), NOW)
    except NoRoom:
        return None


def test_no_new_stores_and_again(inside: Owner) -> None:
    second = inside.call(well, inside.db)
    assert inside.call(keep, inside.db) == second
    assert change(inside, second, "drain").status_code == 200
    assert inside.call(keep, inside.db) is None
    [other] = [one for one in page(inside)["servers"] if one["id"] == str(second)]
    assert (other["state"], other["used"]) == ("draining", 1)  # what is there stays
    assert change(inside, second, "drain").status_code == 200  # safe to repeat
    assert change(inside, second, "use").status_code == 200
    assert inside.call(keep, inside.db) == second
    assert inside.call(noted, inside.db) == ["server_drained", "server_used"]


async def noted(db: Database) -> list[str]:
    found = await db["operator_log"].find({"action": {"$regex": "^server_"}}).sort("at").to_list()
    return [one["action"] for one in found]


def test_the_main_server_too(inside: Owner) -> None:
    inside.call(two_servers, inside.db)
    assert change(inside, "main", "drain").status_code == 200
    assert page(inside)["servers"][0]["state"] == "draining"


@pytest.mark.parametrize("state", ["setting_up", "testing", "broken", "lost", "ended"])
def test_a_button_never_skips_the_test(inside: Owner, state: str) -> None:
    """A server gets stores only after its test has passed (FR-916)."""
    name = inside.call(in_state, inside.db, state)
    for what in ("use", "drain"):
        refused = change(inside, name, what)
        assert refused.status_code == 409 and code(refused) == "not_possible_now"
    assert page(inside)["servers"][-1]["state"] == state


async def in_state(db: Database, state: str) -> UUID:
    return await add(db, state=state)


def test_a_server_that_is_not_there(inside: Owner) -> None:
    missing = change(inside, uuid4(), "drain")
    assert missing.status_code == 404 and code(missing) == "server_not_found"
    assert change(inside, "something", "drain").status_code == 422
