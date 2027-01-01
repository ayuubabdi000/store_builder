"""A server that only one store uses: asked for, paid, and given, in this order (015, FR-1420)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import NoRoom, PlaceData, RequestData
from store_builder.sandbox.provider import MOST_SHOPS
from tests.filled import Owner, new_owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_places import add, online
from tests.integration.test_reserved_power import (
    amina,
    change,
    now,
    on_servers,
    power,
    settle,
    size,
)
from tests.shop import API

PRICE = {"price_minor": 12_000, "currency": "USD", "months": 3}


def server(inside: Owner, **more: Any) -> UUID:
    async def work() -> UUID:
        name = await add(inside.db, **{"most": 5, **more})
        await inside.db["servers"].update_one({"_id": name}, {"$set": {"seen_at": now()}})
        await inside.db["server_looks"].update_many({"server_id": name}, {"$set": {"at": now()}})
        return name

    return UUID(str(inside.call(work)))


def ask(owner: Owner) -> Any:
    return owner.post(f"{owner.stores[0].path}/own-server")


def says_paid(owner: Owner, reference: str = "TX-777777") -> Any:
    return owner.post(f"{owner.stores[0].path}/own-server/payment", {"reference": reference})


def newest(inside: Owner) -> dict[str, Any]:
    found: dict[str, Any] = inside.client.get(f"{OP}/traffic").json()["requests"][0]
    return found


def act(inside: Owner, what: str, body: dict[str, Any]) -> Any:
    return inside.post(f"{OP}/server-requests/{newest(inside)['id']}/{what}", body)


def paid_for(inside: Owner, owner: Owner) -> None:
    assert ask(owner).status_code == 201
    assert act(inside, "offer", PRICE).status_code == 200
    assert says_paid(owner).status_code == 200
    assert act(inside, "payment", {"decision": "confirmed"}).status_code == 200


def state(owner: Owner) -> Any:
    return owner.client.get(f"{API}/account/power").json()["stores"][0]["server"]["state"]


def arrived(owner: Owner) -> None:
    """The copies are ready on the new server."""

    async def work() -> None:
        place = await owner.db["places"].find_one({"_id": owner.stores[0].id})
        assert place and "moving" in place
        target = place["moving"]["server_id"]
        await PlaceData(owner.db).has_moved(owner.stores[0].id, target, now())

    owner.call(work)


def test_asking_twice_is_one_request(inside: Owner, amina: Owner) -> None:
    assert ask(amina).status_code == ask(amina).status_code == 201
    assert len(inside.client.get(f"{OP}/traffic").json()["requests"]) == 1
    assert state(amina) == "asked"


def test_only_a_payment_leads_to_a_server(inside: Owner, amina: Owner) -> None:
    empty = {"server_id": str(server(inside))}
    ask(amina)
    assert says_paid(amina).status_code == 409  # there is no price yet
    assert act(inside, "give", empty).status_code == 409
    assert act(inside, "payment", {"decision": "confirmed"}).status_code == 409
    assert act(inside, "offer", PRICE).status_code == 200
    assert act(inside, "give", empty).status_code == 409
    assert act(inside, "payment", {"decision": "confirmed"}).status_code == 409  # nobody paid
    assert says_paid(amina, "?").status_code == 422
    assert says_paid(amina).status_code == 200
    assert act(inside, "offer", {**PRICE, "price_minor": 99}).status_code == 409  # too late
    assert act(inside, "give", empty).status_code == 409  # not before somebody has looked
    assert act(inside, "payment", {"decision": "refused", "why": ""}).status_code == 409
    assert act(inside, "payment", {"decision": "refused", "why": "Not there."}).status_code == 200
    assert act(inside, "give", empty).status_code == 409
    assert says_paid(amina, "TX-888888").status_code == 200
    assert act(inside, "payment", {"decision": "confirmed"}).status_code == 200
    assert act(inside, "give", empty).status_code == 200
    assert act(inside, "give", empty).status_code == 409 and state(amina) == "given"


def test_a_no_and_asking_again(inside: Owner, amina: Owner) -> None:
    ask(amina)
    assert act(inside, "refuse", {"why": "No server now."}).status_code == 200
    [one] = amina.client.get(f"{API}/account/power").json()["stores"]
    assert one["server"]["state"] == "refused" and one["server"]["why"] == "No server now."
    assert ask(amina).status_code == 201 and state(amina) == "asked"


def test_the_store_moves_there_and_nobody_else(inside: Owner, amina: Owner) -> None:
    """Not even although two places are left there: a store has at most 8 copies."""
    mine = server(inside, most=10)
    paid_for(inside, amina)
    assert act(inside, "give", {"server_id": str(mine)}).status_code == 200
    assert settle(amina) == (1, 0) and size(amina, amina.stores[0]) == 1  # until it is ready
    arrived(amina)
    assert power(amina) == ["own"] and size(amina, amina.stores[0]) == 8
    assert settle(amina) == (0, 0)

    async def others() -> list[Any]:
        places = PlaceData(amina.db)
        await places.begin(MOST_SHOPS, now())
        found = [await places.keep(uuid4(), now()) for _ in range(MOST_SHOPS)]
        with pytest.raises(NoRoom):
            await places.keep(uuid4(), now())
        return found

    assert set(amina.call(others)) == {"main"}


def test_only_an_empty_server(
    app: FastAPI, client: TestClient, inside: Owner, amina: Owner
) -> None:
    full, hers = server(inside, used=1), server(inside)

    async def somebody() -> None:
        place = {"_id": uuid4(), "server_id": full, "state": "used", "at": now()}
        await inside.db["places"].insert_one(place)

    inside.call(somebody)
    paid_for(inside, amina)
    assert act(inside, "give", {"server_id": str(full)}).status_code == 409
    assert act(inside, "give", {"server_id": str(uuid4())}).status_code == 409
    assert act(inside, "give", {"server_id": str(hers)}).status_code == 200
    yusuf = new_owner(app, client, "yusuf@example.com")
    yusuf.add_store("Shoes")
    paid_for(inside, yusuf)
    assert act(inside, "give", {"server_id": str(hers)}).status_code == 409


def test_a_lost_server_and_its_way_back(inside: Owner, amina: Owner) -> None:
    mine, store = server(inside), amina.stores[0]
    paid_for(inside, amina)
    act(inside, "give", {"server_id": str(mine)})
    settle(amina)
    arrived(amina)
    silent = {"trouble": "silent", "seen_at": now() - timedelta(minutes=20)}
    change(amina, "servers", {"_id": mine}, {"$set": silent})
    lost = now() - timedelta(minutes=15)
    assert amina.call(PlaceData(amina.db).leave_lost, mine, MOST_SHOPS, now(), lost) == (1, 0)
    assert size(amina, store) == 1 and settle(amina) == (0, 0)
    well = {"$set": {"state": "ready", "seen_at": now()}, "$unset": {"trouble": 1}}
    change(amina, "servers", {"_id": mine}, well)
    assert settle(amina) == (1, 0)
    arrived(amina)
    assert size(amina, store) == 5


def test_more_time_and_the_end(inside: Owner, amina: Owner) -> None:
    """Asking again while it runs adds to the end. Afterwards the store goes on without a break."""
    mine, requests = server(inside), RequestData(amina.db)
    paid_for(inside, amina)
    act(inside, "give", {"server_id": str(mine)})
    settle(amina)
    arrived(amina)
    first = newest(inside)["until"]
    paid_for(inside, amina)
    assert act(inside, "give", {"server_id": str(mine)}).status_code == 200
    assert newest(inside)["until"] > first
    assert settle(amina) == (0, 0)
    assert amina.call(requests.end_old, now() + timedelta(days=100)) == 0
    assert amina.call(requests.near_end, now() + timedelta(days=200), now()) == [amina.stores[0].id]
    assert amina.call(requests.near_end, now() + timedelta(days=200), now()) == []
    assert amina.call(requests.end_old, now() + timedelta(days=200)) == 1
    assert state(amina) == "ended"
    assert settle(amina) == (1, 0) and size(amina, amina.stores[0]) == 1
    found = amina.call(amina.db["servers"].find_one, {"_id": mine})
    assert "only_for" not in found and found["used"] == 1


def test_a_server_of_a_deleted_store_is_free_again(inside: Owner, amina: Owner) -> None:
    mine = server(inside)
    paid_for(inside, amina)
    act(inside, "give", {"server_id": str(mine)})
    amina.call(amina.db["server_requests"].delete_many, {})
    amina.call(RequestData(amina.db).end_old, now())
    assert "only_for" not in amina.call(amina.db["servers"].find_one, {"_id": mine})
