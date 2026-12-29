"""What the operator decides about an order: "yes", "nothing was bought", "this is the server", and
"try again" (010, FR-925, FR-929)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest

from store_builder.hosting.base import Purchase
from store_builder.hosting.offers import save_offers
from store_builder.hosting.pretend import MONTH, Pretend
from tests.filled import Owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_server_orders import CHARGED, NEED, World


@pytest.fixture
def world(inside: Owner) -> World:
    return World(inside.db)


def press(inside: Owner, order: Any, what: str, **body: Any) -> Any:
    return inside.post(f"{OP}/servers/orders/{order['_id']}/{what}", body)


def shown(inside: Owner) -> dict[str, Any]:
    found: dict[str, Any] = inside.client.get(f"{OP}/servers").json()["orders"][0]
    return found


def rounds(inside: Owner, world: World, count: int) -> dict[str, Any]:
    for _ in range(count):
        inside.call(world.round)
    found: dict[str, Any] = inside.call(world.order)
    return found


def unclear(inside: Owner, world: World, mistake: Any = "never_arrived") -> dict[str, Any]:
    inside.call(world.begin)
    world.provider.mistakes["buy"] = [mistake]
    found: dict[str, Any] = inside.call(world.until, "unclear", 40)
    return found


def waits(inside: Owner, world: World) -> dict[str, Any]:
    async def begin() -> None:
        await world.begin(highest_price=1)

    inside.call(begin)
    return rounds(inside, world, 1)


# Yes


def test_yes(inside: Owner, world: World) -> None:
    order = waits(inside, world)
    seen = shown(inside)
    assert (seen["state"], seen["can"]) == ("waits", ["approve", "end"])
    assert "limit" in seen["why"] and seen["needed"] == NEED
    assert press(inside, order, "approve", needed=NEED).status_code == 200
    assert (shown(inside)["state"], shown(inside)["approved_by"]) == ("reserved", "operator")
    order = rounds(inside, world, 8)
    assert order["state"] == "done" and world.provider.charged == [CHARGED]


def test_yes_to_something_else(inside: Owner, world: World) -> None:
    order = waits(inside, world)
    assert code(press(inside, order, "approve", needed=NEED - 1)) == "order_changed"
    for wrong in ({}, {"needed": "5667"}, {"needed": 0}, {"needed": NEED, "more": 1}):
        assert press(inside, order, "approve", **wrong).status_code == 422
    inside.call(world.hosting.switch, False, world.now)
    assert code(press(inside, order, "approve", needed=NEED)) == "buying_off"
    inside.call(world.hosting.switch, True, world.now)

    async def back() -> None:
        await world.hosting.change(world.now, "back:1", lambda book: book.back(1, "back:1"))

    inside.call(back)
    assert code(press(inside, order, "approve", needed=NEED)) == "not_covered"
    assert shown(inside)["state"] == "waits" and world.provider.charged == []


# No, or nothing was bought


def test_no(inside: Owner, world: World) -> None:
    """The money stays free, and they are not asked again for a day."""
    order = waits(inside, world)
    assert press(inside, order, "end").status_code == 200
    assert shown(inside)["state"] == "ended"
    rounds(inside, world, 30)
    assert len(inside.call(world.all_orders)) == 1 and world.provider.charged == []
    world.now += timedelta(days=1)
    inside.call(save_offers, world.provider, world.hosting, world.now)
    assert rounds(inside, world, 1)["_id"] != order["_id"]


def test_nothing_was_bought(inside: Owner, world: World) -> None:
    order = unclear(inside, world)
    assert shown(inside)["can"] == ["found", "end"]
    assert inside.call(world.money) == (0, NEED)
    assert press(inside, order, "end").status_code == 200
    assert inside.call(world.money) == (NEED, 0)
    # The need is still there, and now it is safe to buy.
    done = rounds(inside, world, 10)
    assert done["state"] == "done" and done["_id"] != order["_id"]
    assert world.provider.charged == [CHARGED] and world.provider.scripts == {}


# This is the server


def test_this_is_the_server(inside: Owner, world: World) -> None:
    """They have set it up by hand, under another name, with the script."""
    order = unclear(inside, world)

    async def by_hand() -> int:
        [script] = world.provider.scripts
        await Pretend.buy(world.provider, Purchase(MONTH, 1130, 19, "another-name", script))
        return (await world.provider.servers())[0].id

    number = inside.call(by_hand)
    assert press(inside, order, "found", provider_id=number).status_code == 200
    done = rounds(inside, world, 8)
    assert (done["state"], done["provider_id"], done["_id"]) == ("done", number, order["_id"])
    assert world.provider.charged == [CHARGED]


def test_a_server_that_was_there_before(inside: Owner, world: World) -> None:
    """Such as the main one. It would get the firewall, and nobody could reach it any more."""

    async def before() -> int:
        script = await world.provider.add_script("main", "x")
        await Pretend.buy(world.provider, Purchase(MONTH, 1130, 19, "main", script))
        return (await world.provider.servers())[0].id

    number = inside.call(before)
    order = unclear(inside, world)
    assert code(press(inside, order, "found", provider_id=number)) == "server_known"
    rounds(inside, world, 5)
    assert shown(inside)["state"] == "unclear" and world.provider.closed == {}


def test_a_number_that_does_not_exist(inside: Owner, world: World) -> None:
    order = unclear(inside, world)
    assert press(inside, order, "found", provider_id=999).status_code == 200
    rounds(inside, world, 1)
    seen = shown(inside)
    assert seen["state"] == "unclear" and "no server with this number" in seen["why"]
    assert press(inside, order, "end").status_code == 200


# Try again


def test_try_again(inside: Owner, world: World) -> None:
    inside.call(world.begin)
    world.there.status = 500
    order = inside.call(world.until, "needs_owner", 20)
    assert shown(inside)["can"] == ["again"]
    world.there.status = 200
    assert press(inside, order, "again").status_code == 200
    assert rounds(inside, world, 6)["state"] == "done" and world.provider.charged == [CHARGED]


# What is not possible


@pytest.mark.parametrize(
    ("what", "body"),
    [("approve", {"needed": NEED}), ("end", {}), ("found", {"provider_id": 5}), ("again", {})],
)
def test_the_wrong_moment(inside: Owner, world: World, what: str, body: dict[str, Any]) -> None:
    inside.call(world.begin)
    order = rounds(inside, world, 1)
    assert order["state"] == "bought" and shown(inside)["can"] == []
    before = inside.call(world.money)
    for one in (order, {"_id": uuid4()}):
        assert code(press(inside, one, what, **body)) == "not_possible_now"
    assert inside.call(world.money) == before and shown(inside)["state"] == "bought"


def test_what_was_pressed_is_recorded(inside: Owner, world: World) -> None:
    press(inside, waits(inside, world), "end")

    async def read() -> list[str]:
        found = await inside.db["operator_log"].find().sort("at", -1).to_list()
        return [one["action"] for one in found]

    assert inside.call(read)[0] == "server_order_end"
