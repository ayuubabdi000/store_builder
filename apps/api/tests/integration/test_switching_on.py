"""The day on which credits begin, and owners from before (008, FR-715, US6)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.accounts.plans import look as look_at_plans
from store_builder.core.database import CreditData, PlanData
from store_builder.credits.start import look
from store_builder.usage.limits import NORMAL
from tests.crediting import begin
from tests.filled import Owner, new_owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_plans import PAID, buy, offer
from tests.integration.test_plans import seen as plan_of
from tests.shop import API

DAY = timedelta(days=1)
MINE = f"{API}/account/credits"


@pytest.fixture(autouse=True)
def settings(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits, app.state.settings.mail_provider = "on", "pretend"
    yield
    app.state.settings.owner_limits, app.state.settings.mail_provider = "off", "off"


@pytest.fixture
def ready(inside: Owner) -> Owner:
    """The operator sells a plan with credits, so owners have something to choose."""
    offer(inside, name="Small", credits=300)
    return inside


def in_days(days: int) -> str:
    return f"{datetime.now(UTC) + days * DAY:%Y-%m-%d}"


def choose(boss: Owner, days: int = 40) -> Any:
    return boss.client.put(f"{OP}/credits/day", json={"day": in_days(days)})


def day_of(boss: Owner) -> datetime:
    return datetime.fromisoformat(boss.client.get(f"{OP}/credits").json()["begins"])


def go(app: FastAPI, person: Owner, now: datetime) -> dict[str, int]:
    done: dict[str, int] = person.call(look, CreditData(person.db), app.state.settings, now)
    return done


def told(person: Owner) -> list[str]:
    async def read() -> list[str]:
        found = person.db["messages"].find({"user_id": person.id, "kind": {"$regex": "^credits_"}})
        return [one["kind"] for one in await found.sort("created_at", 1).to_list()]

    found: list[str] = person.call(read)
    return found


def user(person: Owner) -> dict:
    async def read() -> Any:
        return await person.db["users"].find_one({"_id": person.id})

    found: dict = person.call(read)
    return found


# Choosing the day


def test_the_day_is_at_least_thirty_days_away(ready: Owner) -> None:
    before = ready.client.get(f"{OP}/credits").json()
    assert before["begins"] is None
    for days in (-1, 0, 29, 30):  # the thirtieth has begun already, so it is a bit too near
        refused = choose(ready, days)
        assert refused.status_code == 409 and code(refused) == "too_soon", days
    assert choose(ready, 31).status_code == 200
    assert day_of(ready).hour == 0 and day_of(ready) - datetime.now(UTC) >= 30 * DAY
    assert before["earliest"] == in_days(31)
    assert "credits_day_chosen" in ready.client.get(f"{OP}/log").text


def test_it_can_be_moved_and_stopped_until_then(ready: Owner) -> None:
    choose(ready, 40)
    assert choose(ready, 60).status_code == 200
    assert code(choose(ready, 20)) == "too_soon"
    assert f"{day_of(ready):%Y-%m-%d}" == in_days(60)
    assert ready.client.delete(f"{OP}/credits/day").status_code == 204
    assert ready.client.get(f"{OP}/credits").json()["begins"] is None


def test_afterwards_there_is_no_way_back(ready: Owner) -> None:
    async def begun() -> None:
        past = {"$set": {"credits_from": datetime.now(UTC) - DAY}}
        await ready.db["settings"].update_one({"_id": "owners"}, past)

    choose(ready)
    ready.call(begun)
    assert code(choose(ready, 60)) == "begun"
    assert code(ready.client.delete(f"{OP}/credits/day")) == "begun"


def test_not_without_something_to_choose(inside: Owner) -> None:
    """Otherwise everybody would lose the AI, and nobody could pay for it."""
    assert code(choose(inside)) == "nothing_to_buy"
    offer(inside)  # a plan without credits
    assert code(choose(inside)) == "nothing_to_buy"


@pytest.mark.parametrize("wrong", [{"day": "soon"}, {"day": None}, {}, {"day": "2027-13-01"}])
def test_wrong_days(ready: Owner, wrong: dict) -> None:
    assert ready.client.put(f"{OP}/credits/day", json=wrong).status_code == 422


# Until the day


def test_everything_is_as_before_until_the_day(ready: Owner, owner: Owner) -> None:
    choose(ready)
    found = owner.client.get(f"{API}/notes").json()["credits_from"]
    assert datetime.fromisoformat(found["begins"]) == day_of(ready)
    assert set(owner.client.get(f"{API}/account").json()["use"]) == set(NORMAL)
    mine = owner.client.get(MINE).json()
    assert mine["on"] is False and mine["offer"] is None
    plan = plan_of(owner)
    assert plan["credits_on"] is False and datetime.fromisoformat(plan["credits_from"]) == day_of(
        ready
    )
    # The operator needs no note, and nobody does without a day.
    assert ready.client.get(f"{API}/notes").json()["credits_from"] is None
    ready.client.delete(f"{OP}/credits/day")
    assert owner.client.get(f"{API}/notes").json()["credits_from"] is None
    assert plan_of(owner)["credits_from"] is None


def test_three_messages_and_each_once(app: FastAPI, ready: Owner, owner: Owner) -> None:
    owner.add_store("Bee")
    choose(ready)
    day = day_of(ready)
    for left, new in ((31, 0), (30, 1), (29, 0), (8, 0), (7, 1), (6.9, 0), (1, 1), (0.5, 0)):
        assert go(app, owner, day - left * DAY)["told"] == new, left
    assert told(owner) == ["credits_30", "credits_7", "credits_1"]
    assert told(ready) == []


def test_a_late_look_sends_only_the_newest(app: FastAPI, ready: Owner, owner: Owner) -> None:
    """The server was off for a while, and one message is enough."""
    owner.add_store("Bee")
    choose(ready)
    assert go(app, owner, day_of(ready) - 5 * DAY)["told"] == 1
    assert told(owner) == ["credits_7"]


def test_another_day_is_told_anew(app: FastAPI, ready: Owner, owner: Owner) -> None:
    owner.add_store("Bee")
    choose(ready, 31)
    go(app, owner, day_of(ready) - 30 * DAY)
    choose(ready, 60)
    assert go(app, owner, day_of(ready) - 31 * DAY)["told"] == 0
    assert go(app, owner, day_of(ready) - 30 * DAY)["told"] == 1


def test_who_gets_no_message(app: FastAPI, client: TestClient, ready: Owner, owner: Owner) -> None:
    """Somebody without a store of their own has nothing to lose. Helpers have an owner."""
    choose(ready)
    assert go(app, owner, day_of(ready) - 7 * DAY)["told"] == 0
    app.state.settings.mail_provider = "off"
    owner.add_store("Bee")
    assert go(app, owner, day_of(ready) - 7 * DAY)["told"] == 0
    app.state.settings.mail_provider = "pretend"
    assert go(app, owner, day_of(ready) - 7 * DAY)["told"] == 1


# The day, and afterwards


def test_an_owner_without_a_plan(app: FastAPI, ready: Owner, owner: Owner) -> None:
    """Like somebody whose plan has just ended: 14 more days online, and nothing is deleted."""
    store = owner.add_store("Bee")
    choose(ready)
    day = day_of(ready)
    assert go(app, owner, day - timedelta(seconds=1))["begun"] == 0
    assert go(app, owner, day)["begun"] == 1  # and not the operator
    assert go(app, owner, day + DAY)["begun"] == 0
    plan = user(owner)["plan"]
    assert (plan["name"], plan["paid_until"], plan["stopped"]) == ("Before", day, False)
    assert plan["limits"] == NORMAL and "plan" not in user(ready)

    plans, all_settings = PlanData(owner.db), app.state.settings
    for later, closed in ((13 * DAY, []), (14 * DAY, ["unpaid"])):
        owner.call(look_at_plans, plans, all_settings, day + later)
        assert owner.record(store).get("closed_for", []) == closed
    assert owner.record(store) is not None


def test_buying_brings_everything_back(app: FastAPI, ready: Owner, owner: Owner) -> None:
    store = owner.add_store("Bee")
    choose(ready)
    day = day_of(ready)
    go(app, owner, day)
    owner.call(look_at_plans, PlanData(owner.db), app.state.settings, day + 15 * DAY)
    assert owner.record(store)["closed_for"] == ["unpaid"]
    [plan] = [one for one in ready.client.get(f"{OP}/plans").json()["plans"]]
    buy(ready, owner, plan)
    assert owner.record(store)["closed_for"] == []


def test_a_paid_plan_from_before_brings_credits(app: FastAPI, inside: Owner, owner: Owner) -> None:
    """Somebody paid for AI work, before plans had credits. They must not lose it."""
    old = offer(inside, name="Old", months=3)
    buy(inside, owner, old)
    path = f"{OP}/plans/{old['id']}"
    now_with = {**PAID, "name": "Old", "months": 3, "credits": 300}
    assert inside.client.put(path, json=now_with).is_success
    owner.add_store("Bee")
    choose(inside)
    day = day_of(inside)
    assert go(app, owner, day)["credited"] == 1
    assert go(app, owner, day + DAY)["credited"] == 0
    plan = user(owner)["plan"]
    assert plan["name"] == "Old" and plan["credits"] == 300 and plan["paid_until"] > day
    data = CreditData(owner.db)

    async def left(at: datetime) -> int:
        return (await data.read(owner.id, at)).left

    assert owner.call(left, day) == 300
    assert owner.call(left, day + 32 * DAY) == 300  # the next month, and not both
    assert owner.call(left, plan["paid_until"]) == 0
    assert owner.call(data.wrong_sums) == []


def test_a_plan_that_is_offered_no_more(app: FastAPI, inside: Owner, owner: Owner) -> None:
    """Its credits are those of the cheapest plan that is offered on that day."""
    buy(inside, owner, offer(inside, name="Gone", months=3))
    offer(inside, name="Big", price_minor=2_499, credits=1_000)
    offer(inside, name="Small", credits=300)
    owner.add_store("Bee")
    choose(inside)
    go(app, owner, day_of(inside))
    assert user(owner)["plan"]["credits"] == 300


def test_new_people_are_not_from_before(app: FastAPI, client: TestClient, ready: Owner,
                                        owner: Owner) -> None:  # fmt: skip
    choose(ready)
    day = day_of(ready)
    go(app, owner, day)
    store = owner.add_store("Later")

    async def made_later() -> None:
        change = {"$set": {"created_at": day + DAY}}
        await owner.db["workspaces"].update_one({"_id": store.workspace}, change)

    owner.call(made_later)
    assert go(app, owner, day + 2 * DAY)["begun"] == 0 and "plan" not in user(owner)


def test_ai_stops_at_once_on_the_day(app: FastAPI, ready: Owner, owner: Owner) -> None:
    """Not only after the timer has looked, which can take an hour."""
    owner.add_store("Bee")

    async def begun() -> None:
        now = datetime.now(UTC)
        day = {"credits_from": now - timedelta(minutes=1), "updated_at": now}
        await owner.db["settings"].update_one({"_id": "owners"}, {"$set": day}, upsert=True)

    owner.call(begun)
    from store_builder.core.errors import AppError

    with pytest.raises(AppError) as found:
        owner.call(begin, owner.db, owner.id)
    assert found.value.body.code == "no_plan"


def test_what_the_operator_reads_before(ready: Owner, owner: Owner) -> None:
    """How many people it is about."""
    owner.add_store("Bee")
    assert ready.client.get(f"{OP}/credits").json()["without_plan"] == 1


def test_only_the_operator_chooses(ready: Owner, owner: Owner) -> None:
    assert owner.client.put(f"{OP}/credits/day", json={"day": in_days(40)}).status_code == 404
    assert owner.client.delete(f"{OP}/credits/day").status_code == 404
