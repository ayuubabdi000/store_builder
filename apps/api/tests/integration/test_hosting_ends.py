"""Hosting that nobody pays for any more: exactly so many days, notes before and during them, a
place that is free again, nothing deleted, and coming back (010, FR-919, FR-920, FR-931,
BD-EXP-001)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI

from store_builder.accounts.plans import bring_back
from store_builder.core.database import HostingData, PlaceData, PlanData
from store_builder.sandbox.provider import MOST_SHOPS
from tests.filled import Owner, Store, counts
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_places import add, online
from tests.integration.test_plans import LIMITS as OWNER_LIMITS
from tests.integration.test_plans import decide, go_round, offer, seen, send

# T857 and T860 build it, and take these marks away. What has no mark holds already.
t857 = pytest.mark.xfail(reason="T857 is not built yet", strict=True)
t860 = pytest.mark.xfail(reason="T860 is not built yet", strict=True)
END = datetime.now(UTC).replace(microsecond=0) + timedelta(days=30)
SECOND = timedelta(seconds=1)


def days(number: float) -> timedelta:
    return timedelta(days=number)


@pytest.fixture
def store(app: FastAPI, owner: Owner) -> Iterator[Store]:
    """Online on the main server, with a plan that ends at END, and an email service."""
    settings = app.state.settings
    before = (settings.deployment_provider, settings.mail_provider)
    settings.deployment_provider, settings.mail_provider = "server", "smtp"
    made = owner.add_store("Zebra")
    owner.call(give_plan, owner)
    owner.call(PlaceData(owner.db).begin, MOST_SHOPS, datetime.now(UTC))
    yield made
    settings.deployment_provider, settings.mail_provider = before


async def give_plan(owner: Owner) -> None:
    plan = {"name": "Small", "limits": OWNER_LIMITS, "since": END - days(30), "paid_until": END}
    plan |= {"warned": [14, 7, 1], "stopped": False}
    await owner.db["users"].update_one({"_id": owner.id}, {"$set": {"plan": plan}})


def grace(inside: Owner, number: int | None) -> None:
    async def work() -> None:
        await HostingData(inside.db).set_limits({"grace_days": number}, datetime.now(UTC))

    inside.call(work)


def closed_for(owner: Owner, store: Store) -> list[str]:
    found: list[str] = owner.record(store).get("closed_for", [])
    return found


def place(owner: Owner, store: Store) -> dict[str, Any] | None:
    found: dict[str, Any] | None = owner.call(PlaceData(owner.db).of, store.id)
    return found


def letters(owner: Owner) -> list[str]:
    async def work() -> list[str]:
        query = {"user_id": owner.id, "kind": {"$regex": "^plan_"}}
        found = await owner.db["messages"].find(query).sort("created_at", 1).to_list()
        return [one["kind"] for one in found]

    found: list[str] = owner.call(work)
    return found


def pay(owner: Owner, inside: Owner, months: int = 1) -> None:
    plan = offer(inside, months=months)
    assert send(owner, plan).status_code == 201 and decide(inside).status_code == 204


# How long


def test_exactly_fourteen_days(app: FastAPI, owner: Owner, store: Store) -> None:
    go_round(app, owner, END + days(14) - SECOND)
    assert closed_for(owner, store) == [] and place(owner, store)
    assert go_round(app, owner, END + days(14))["stopped"] == 1
    assert closed_for(owner, store) == ["unpaid"]


@t857
@pytest.mark.parametrize("number", [0, 3, 30])
def test_another_number_of_days(
    app: FastAPI, inside: Owner, owner: Owner, store: Store, number: int
) -> None:
    """The operator can change it, and it counts at once, also for plans that are late already."""
    grace(inside, number)
    offline = datetime.fromisoformat(seen(owner)["offline_at"])
    assert offline == END + days(number)  # and the owner reads it
    go_round(app, owner, END + days(number) - SECOND)
    assert closed_for(owner, store) == []
    go_round(app, owner, END + days(number))
    assert closed_for(owner, store) == ["unpaid"]


def test_without_a_decision_it_stays_at_fourteen(inside: Owner, owner: Owner, store: Store) -> None:
    grace(inside, None)
    assert datetime.fromisoformat(seen(owner)["offline_at"]) == END + days(14)


# Notes


@t857
def test_notes_after_the_end(app: FastAPI, owner: Owner, store: Store) -> None:
    """At the end, and 7 days and 1 day before the store goes offline. Each one comes once."""
    expected = {0: ["plan_late"], 7: ["plan_offline"], 13: ["plan_offline"], 14: ["plan_stopped"]}
    before = 0
    for day in range(16):
        for hour in (0, 6, 12, 18):
            go_round(app, owner, END + days(day) + timedelta(hours=hour))
        found = letters(owner)
        assert found[before:] == expected.get(day, []), day
        before = len(found)


@t857
def test_a_short_time_has_fewer_notes(
    app: FastAPI, inside: Owner, owner: Owner, store: Store
) -> None:
    """With three days, a note about seven would make no sense."""
    grace(inside, 3)
    for day in range(5):
        go_round(app, owner, END + days(day))
    assert letters(owner) == ["plan_late", "plan_offline", "plan_stopped"]


@t857
def test_a_worker_that_was_away_sends_one_note(app: FastAPI, owner: Owner, store: Store) -> None:
    go_round(app, owner, END + days(13.5))
    assert letters(owner) == ["plan_offline"]


# The place, and what stays


def test_the_place_is_kept_during_these_days(app: FastAPI, owner: Owner, store: Store) -> None:
    """BD-EXP-001: hosting stays allocated. Somebody else cannot have it meanwhile."""
    for _ in range(MOST_SHOPS - 1):
        owner.call(online, owner.db)
    go_round(app, owner, END + days(13))
    owner.call(PlaceData(owner.db).begin, MOST_SHOPS, END + days(13))
    assert (place(owner, store) or {})["state"] == "used"
    assert owner.call(PlaceData(owner.db).missing, END + days(13)) == 0


def test_afterwards_the_place_is_free(app: FastAPI, owner: Owner, store: Store) -> None:
    for _ in range(MOST_SHOPS - 1):
        owner.call(online, owner.db)
    go_round(app, owner, END + days(14))
    assert owner.call(PlaceData(owner.db).missing, END + days(14)) == -1
    assert place(owner, store) is None


def test_nothing_is_deleted(app: FastAPI, owner: Owner, store: Store) -> None:
    """Also not a year later (FR-920)."""

    def of_the_store() -> dict[str, int]:
        found = owner.call(counts, owner.db)
        return {name: number for name, number in found.items() if name != "messages"}

    before = of_the_store()
    for later in (0, 14, 40, 365):
        go_round(app, owner, END + days(later))
    assert of_the_store() == before
    assert closed_for(owner, store) == ["unpaid"]


# Unpaid days


def unpaid(inside: Owner) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = inside.client.get(f"{OP}/servers").json()["unpaid"]
    return found


async def late_since(owner: Owner, number: float) -> None:
    until = datetime.now(UTC) - days(number)
    change = {"plan.paid_until": until, "plan.since": until - days(30)}
    await owner.db["users"].update_one({"_id": owner.id}, {"$set": change})


@t860
def test_unpaid_days_are_shown(app: FastAPI, inside: Owner, owner: Owner, store: Store) -> None:
    """Only full days in which a store of theirs had its place (FR-931)."""
    assert unpaid(inside) == []
    owner.call(late_since, owner, 3.6)
    [one] = unpaid(inside)
    assert (one["email"], one["days"]) == (owner.email, 3)
    # After it went offline, no more days are added.
    owner.call(late_since, owner, 20)
    go_round(app, owner)
    [one] = unpaid(inside)
    assert one["days"] == 14
    pay(owner, inside)
    assert unpaid(inside) == []


@t860
def test_without_a_store_online_nothing_is_unpaid(inside: Owner, owner: Owner) -> None:
    owner.call(give_plan, owner)
    owner.call(late_since, owner, 5)
    assert unpaid(inside) == []


# Coming back


def stop(app: FastAPI, owner: Owner) -> None:
    owner.call(late_since, owner, 15)
    assert go_round(app, owner)["stopped"] == 1


def test_it_comes_back_after_a_payment(
    app: FastAPI, inside: Owner, owner: Owner, store: Store
) -> None:
    stop(app, owner)
    assert closed_for(owner, store) == ["unpaid"]
    pay(owner, inside)
    assert closed_for(owner, store) == [] and (place(owner, store) or {})["server_id"] == "main"


def fill_main(owner: Owner) -> None:
    for _ in range(MOST_SHOPS):
        owner.call(online, owner.db)


async def second_server(db: Any) -> Any:
    name = await add(db, most=3)
    await db["servers"].update_one({"_id": name}, {"$set": {"seen_at": datetime.now(UTC)}})
    return name


def test_it_comes_back_on_another_server(
    app: FastAPI, inside: Owner, owner: Owner, store: Store
) -> None:
    stop(app, owner)
    fill_main(owner)
    name = owner.call(second_server, owner.db)
    pay(owner, inside)
    assert closed_for(owner, store) == [] and (place(owner, store) or {})["server_id"] == name


@t857
def test_without_room_it_waits_and_comes_back_by_itself(
    app: FastAPI, inside: Owner, owner: Owner, store: Store
) -> None:
    """They have paid. So they are first in line, and do not have to press anything."""
    stop(app, owner)
    plan = offer(inside)
    assert send(owner, plan).status_code == 201  # there was room at that moment
    fill_main(owner)
    app.state.settings.hosting_provider = "pretend"
    try:
        assert decide(inside).status_code == 204
        found = seen(owner)
        assert (found["state"], found["waits"]) == ("runs", "paid")
        assert closed_for(owner, store) == ["unpaid"]  # and not as if they had closed it
        owner.call(second_server, owner.db)
        go_round(app, owner)
        assert closed_for(owner, store) == [] and place(owner, store)
        assert seen(owner)["waits"] is None
    finally:
        app.state.settings.hosting_provider = "off"


def test_what_the_owner_closed_stays_closed(
    app: FastAPI, inside: Owner, owner: Owner, store: Store
) -> None:
    async def close() -> None:
        change = {"$set": {"closed_for": ["owner"]}}
        await owner.db["stores"].update_one({"_id": store.id}, change)

    owner.call(close)
    stop(app, owner)
    pay(owner, inside)
    assert closed_for(owner, store) == ["owner"] and place(owner, store) is None
