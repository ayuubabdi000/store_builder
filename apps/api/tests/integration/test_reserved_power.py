"""Plans with reserved power: sold only while it is there, and given to the store that its owner
chooses (015, FR-1415 to FR-1419, SC-1405)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import (
    AccessData,
    PlaceData,
    PlanData,
    RequestData,
    ServerData,
)
from store_builder.hosting.moving import OFTEN, Mover
from store_builder.sandbox.provider import MOST_SHOPS
from tests.crediting import switch_on
from tests.filled import Owner, Store, new_owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_places import online
from tests.integration.test_plans import PAID, PLAN, decide, ends, go_round, offer, seen, send
from tests.shop import API

POWER = f"{API}/account/power"


def now() -> datetime:
    return datetime.now(UTC)


@pytest.fixture(autouse=True)
def on_servers(app: FastAPI) -> Any:
    settings = app.state.settings
    settings.deployment_provider = "server"
    yield
    settings.deployment_provider, settings.mail_provider = "fake", "off"


@pytest.fixture
def amina(app: FastAPI, client: TestClient) -> Owner:
    """She has one store that is online."""
    found = new_owner(app, client, "power@example.com")
    found.add_store("Honey")
    for name in ("server_requests", "store_loads"):  # what every filled store has of them
        found.call(found.db[name].delete_many, {})
    found.call(PlaceData(found.db).begin, MOST_SHOPS, now())
    return found


def copies(inside: Owner, count: int = 3) -> Any:
    return inside.client.put(f"{OP}/traffic", json={"copies": count})


def choose(owner: Owner, store: Store, on: bool = True) -> Any:
    return owner.client.put(f"{store.path}/power", json={"reserved": on})


def power(owner: Owner) -> list[str]:
    return [one["power"] for one in owner.client.get(POWER).json()["stores"]]


def settle(owner: Owner) -> Any:
    return owner.call(PlaceData(owner.db).settle, MOST_SHOPS, now())


def size(owner: Owner, store: Store) -> int:
    async def read() -> int:
        place = await owner.db["places"].find_one({"_id": store.id})
        return int(place.get("size", 1)) if place else 0

    return int(owner.call(read))


def change(owner: Owner, name: str, which: dict, what: dict) -> None:
    async def work() -> None:
        await owner.db[name].update_one(which, what)

    owner.call(work)


def buy(inside: Owner, owner: Owner, plan: dict, reference: str = "TX-12345") -> None:
    assert send(owner, plan, reference).status_code == 201
    assert decide(inside).status_code == 204


def test_nothing_is_sold_before_the_operator_has_decided(inside: Owner, amina: Owner) -> None:
    plan = offer(inside, name="Big", reserved=1)
    offer(inside, name="Small")
    first, second = sorted(seen(amina)["offers"], key=lambda one: one["name"])
    assert (first["reserved"], first["reserved_room"]) == (1, "not_yet")
    assert (second["reserved"], second["reserved_room"]) == (0, None)
    refused = send(amina, plan)
    assert refused.status_code == 409 and code(refused) == "no_reserved_power"
    assert copies(inside).status_code == 200
    assert {one["reserved_room"] for one in seen(amina)["offers"]} == {"yes", None}
    assert send(amina, plan).status_code == 201


def test_more_than_are_online_makes_no_sense(inside: Owner) -> None:
    assert inside.post(f"{OP}/plans", {**PAID, "online": 1, "reserved": 2}).status_code == 422
    for wrong in (1, 9, "many"):
        assert copies(inside, wrong).status_code == 422  # type: ignore[arg-type]


def test_paying_choosing_and_having_it(inside: Owner, amina: Owner) -> None:
    store = amina.stores[0]
    copies(inside)
    buy(inside, amina, offer(inside, name="Big", reserved=1))
    assert power(amina) == ["shared"] and size(amina, store) == 1
    before = amina.record(store)
    answer = choose(amina, store)
    assert answer.status_code == 200, answer.text
    [one] = answer.json()["stores"]
    assert one["power"] == "reserved" and one["chosen"] and one["fixed_until"]
    assert size(amina, store) == 3
    after = amina.record(store)
    after.pop("reserved_at")
    assert after == before  # its address, design, and everything else stay (FR-1418)
    assert choose(amina, store).status_code == 200  # the same again is no change
    found = inside.client.get(f"{OP}/traffic").json()
    assert (found["copies"], found["sold"], found["waiting"]) == (3, 1, 0)


def test_which_store_changes_once_a_day(inside: Owner, amina: Owner) -> None:
    first, second = amina.stores[0], amina.add_store("Candles")
    copies(inside, 2)
    buy(inside, amina, offer(inside, name="Big", reserved=1))
    assert choose(amina, first).status_code == 200
    none = choose(amina, second)
    assert none.status_code == 409 and code(none) == "none_left"
    soon = choose(amina, first, on=False)
    assert soon.status_code == 409 and code(soon) == "once_a_day"
    yesterday = {"$set": {"reserved_at": now() - timedelta(hours=25)}}
    change(amina, "stores", {"_id": first.id}, yesterday)
    assert choose(amina, first, on=False).status_code == 200
    assert choose(amina, second).status_code == 200
    assert (size(amina, first), size(amina, second)) == (1, 2)


def test_only_the_owner_chooses(app: FastAPI, inside: Owner, amina: Owner, owner: Owner) -> None:
    copies(inside)
    buy(inside, owner, offer(inside, name="Big", reserved=1))
    for path in ("power", "own-server", "own-server/payment"):
        body: dict[str, Any] = {"reserved": True} if path == "power" else {"reference": "TX-1234"}
        method = "PUT" if path == "power" else "POST"
        found = owner.client.request(method, f"{amina.stores[0].path}/{path}", json=body)
        assert found.status_code == 404, path
    helper = {"_id": amina.stores[0].id}
    assert amina.call(amina.db["stores"].find_one, helper).get("reserved_at") is None


def test_without_such_a_plan_there_is_none(inside: Owner, amina: Owner) -> None:
    copies(inside)
    assert code(choose(amina, amina.stores[0])) == "none_left"
    buy(inside, amina, offer(inside, name="Small"))
    assert code(choose(amina, amina.stores[0])) == "none_left"


def test_the_last_one_is_kept_for_who_pays(
    app: FastAPI, client: TestClient, inside: Owner, amina: Owner
) -> None:
    """6 places, one is taken, and 5 are needed. So it is there for only one person."""
    yusuf = new_owner(app, client, "yusuf@example.com")
    copies(inside, 5)
    plan = offer(inside, name="Big", reserved=1)
    assert send(amina, plan).status_code == 201
    # Her payment is not checked yet, and already nobody else can buy it.
    assert seen(yusuf)["offers"][0]["reserved_room"] == "not_yet"
    assert code(send(yusuf, plan)) == "no_reserved_power"
    assert seen(amina)["offers"][0]["reserved_room"] == "yes"
    assert decide(inside).status_code == 204
    assert seen(yusuf)["offers"][0]["reserved_room"] == "not_yet"


def test_longer_is_always_possible(inside: Owner, amina: Owner) -> None:
    copies(inside, 5)
    plan = offer(inside, name="Big", reserved=1)
    buy(inside, amina, plan)
    choose(amina, amina.stores[0])
    assert seen(amina)["offers"][0]["reserved_room"] == "yes"
    buy(inside, amina, plan, "TX-22222")


def test_room_that_is_gone_after_paying(inside: Owner, amina: Owner) -> None:
    """The payment counts, the store waits, and gets it as soon as there is room."""
    store = amina.stores[0]
    copies(inside, 5)
    plan = offer(inside, name="Big", reserved=1)
    amina.add_store("Candles", online=False)
    assert send(amina, plan).status_code == 201

    async def others() -> None:  # two stores came in between
        await online(amina.db)
        await online(amina.db)
        await PlaceData(amina.db).begin(MOST_SHOPS, now())

    amina.call(others)
    assert decide(inside).status_code == 204
    answer = choose(amina, store)
    assert answer.status_code == 200 and "waits" in power(amina) and size(amina, store) == 1
    assert inside.client.get(f"{OP}/traffic").json()["waiting"] == 1
    assert settle(amina) == (0, 1)
    assert copies(inside, 4).status_code == 200
    assert settle(amina) == (1, 0) and size(amina, store) == 4 and "reserved" in power(amina)


def test_the_end_of_the_plan(app: FastAPI, inside: Owner, amina: Owner) -> None:
    """The store goes back to shared power, and nothing else happens to it."""
    store = amina.stores[0]
    copies(inside)
    buy(inside, amina, offer(inside, name="Big", reserved=1))
    choose(amina, store)
    ends(amina, -1)
    assert settle(amina) == (0, 0) and size(amina, store) == 3  # some days of patience
    change(amina, "users", {"_id": amina.id}, {"$set": {"plan.stopped": True}})
    assert settle(amina) == (1, 0) and size(amina, store) == 1 and power(amina) == ["shared"]
    change(amina, "users", {"_id": amina.id}, {"$set": {"plan.stopped": False}})
    assert settle(amina) == (1, 0) and size(amina, store) == 3  # it is still the chosen one


def test_a_smaller_plan_begins_when_the_old_one_is_over(inside: Owner, amina: Owner) -> None:
    copies(inside)
    buy(inside, amina, offer(inside, name="Big", reserved=1))
    choose(amina, amina.stores[0])
    buy(inside, amina, offer(inside, name="Small"), "TX-22222")
    assert settle(amina) == (0, 0) and power(amina) == ["reserved"]
    change(amina, "users", {"_id": amina.id}, {"$set": {"plan.before.until": now()}})
    assert settle(amina) == (1, 0) and power(amina) == ["shared"]


def test_the_operator_cannot_promise_more_than_there_is(inside: Owner, amina: Owner) -> None:
    copies(inside)
    buy(inside, amina, offer(inside, name="Big", reserved=1))
    refused = copies(inside, 7)
    assert refused.status_code == 409 and code(refused) == "too_many"
    assert inside.client.get(f"{OP}/traffic").json()["copies"] == 3


def test_whoever_wants_it_is_heard_once_a_week(
    app: FastAPI, inside: Owner, boss: Owner, amina: Owner
) -> None:
    app.state.settings.mail_provider = "pretend"
    for _ in range(3):
        assert amina.post(f"{POWER}/ask").status_code == 200
    told = amina.call(amina.db["messages"].count_documents, {"kind": "power_asked"})
    assert told == 1
    [one] = inside.client.get(f"{OP}/traffic").json()["asked"]
    assert one["email"] == "power@example.com"


def test_everybody_reads_whether_it_is_there(inside: Owner, amina: Owner) -> None:
    """Without an account, and without a change in the database."""
    offer(inside, name="Big", reserved=1, credits=300)
    amina.call(switch_on, amina.db)
    amina.client.cookies.clear()

    def says() -> Any:
        [one] = amina.client.get(f"{API}/prices").json()["plans"]
        return one["reserved"], one["reserved_room"]

    assert says() == (1, "not_yet")
    copies(inside)
    assert says() == (1, "yes")


async def busy(db: Any, store: Store, minutes: int) -> None:
    for minute in range(minutes):
        at = now() - timedelta(minutes=minute)
        one = {"_id": uuid4(), "store_id": store.id, "minute": at, "at": at, "waited": 2}
        await db["store_loads"].insert_one(one)


def test_owners_of_busy_stores_read_it_once_a_week(
    inside: Owner, boss: Owner, amina: Owner
) -> None:
    db, store = amina.db, amina.stores[0]
    data = (ServerData(db), PlaceData(db), AccessData(db), RequestData(db))
    mover = Mover(*data, most=MOST_SHOPS, operator=boss.email)

    def told() -> int:
        return int(amina.call(db["messages"].count_documents, {"kind": "store_busy"}))

    amina.call(busy, db, store, OFTEN - 1)
    amina.call(mover.look, now())
    assert told() == 0
    amina.call(busy, db, store, OFTEN)
    amina.call(mover.look, now())
    assert told() == 0  # there is nothing that would help them yet
    copies(inside)
    for _ in range(2):
        amina.call(mover.look, now())
    assert told() == 1
    amina.call(mover.look, now() + timedelta(days=6))
    assert told() == 1
