"""What Store Builder costs, and who has paid (006, FR-533 to FR-535)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import io
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI

from store_builder.accounts.plans import add_months, look, note_due, paid_until
from store_builder.core.database import PlanData, UsageData
from store_builder.usage.limits import allowance_of
from tests.filled import PASSWORD, Owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.shop import API

PLAN = f"{API}/account/plan"
LIMITS = {"stores": 5, "online": 2, "ai": 50, "searches": 200, "pictures": 100}
PAID = {"name": "Small", "price_minor": 999, "currency": "USD", "months": 1, **LIMITS}
FREE = {"name": "Try it", "free_days": 30, **LIMITS, "ai": 5}


def at(day: str) -> datetime:
    return datetime.fromisoformat(day).replace(tzinfo=UTC)


def offer(inside: Owner, **more: Any) -> dict:
    said = inside.client.put(f"{OP}/how-to-pay", json={"text": "Mobile money 0000, to Boss"})
    assert said.status_code == 200
    made = inside.post(f"{OP}/plans", {**PAID, **more})
    assert made.status_code == 201, made.text
    return next(one for one in made.json()["plans"] if one["name"] == more.get("name", "Small"))


def send(owner: Owner, plan: dict, reference: str = "TX-12345") -> Any:
    price = {"price_minor": plan["price_minor"], "currency": plan["currency"]}
    return owner.post(f"{PLAN}/payments", {"plan_id": plan["id"], **price, "reference": reference})


def decide(inside: Owner, decision: str = "confirmed", why: str = "") -> Any:
    [one] = inside.client.get(f"{OP}/plan-payments").json()
    return inside.post(f"{OP}/plan-payments/{one['id']}", {"decision": decision, "why": why})


def buy(inside: Owner, owner: Owner, plan: dict) -> None:
    assert send(owner, plan).status_code == 201
    assert decide(inside).status_code == 204


def seen(owner: Owner) -> dict:
    return owner.client.get(PLAN).json()


def go_round(app: FastAPI, owner: Owner, now: datetime | None = None) -> dict[str, int]:
    settings = app.state.settings
    return owner.call(look, PlanData(owner.db), settings, now or datetime.now(UTC))


def ends(owner: Owner, days: float) -> None:
    """Moves the end of the plan to so many days from now."""

    async def move() -> None:
        until = datetime.now(UTC) + timedelta(days=days)
        begun = datetime.now(UTC) - timedelta(days=60)
        change = {"plan.paid_until": until, "plan.since": begun}
        await owner.db["users"].update_one({"_id": owner.id}, {"$set": change})

    owner.call(move)


def limits(app: FastAPI, owner: Owner) -> dict[str, int]:
    app.state.settings.owner_limits = "on"
    found = owner.call(allowance_of, app.state.settings, UsageData(owner.db), owner.id, owner.email)
    return found.limits


def test_months() -> None:
    assert add_months(at("2027-01-31"), 1) == at("2027-02-28")
    assert add_months(at("2027-11-15"), 3) == at("2028-02-15")
    now = at("2027-03-10")
    runs = {"paid_until": at("2027-03-20"), "stopped": False}
    assert paid_until(None, 1, now) == at("2027-04-10")
    assert paid_until(runs, 1, now) == at("2027-04-20")
    assert paid_until({**runs, "paid_until": at("2027-03-05")}, 1, now) == at("2027-04-05")
    assert paid_until({**runs, "stopped": True}, 1, now) == at("2027-04-10")


@pytest.mark.parametrize(
    ("left", "length", "warned", "due"),
    [
        (15, 30, [], None),
        (14, 30, [], 14),
        (13, 30, [14], None),
        (7, 30, [14], 7),
        (0.5, 30, [14, 7], 1),
        (0.5, 30, [], 1),  # the server was off for a while, and one note is enough
        (-1, 30, [14, 7, 1], 0),
        (-2, 30, [14, 7, 1, 0], None),
        (14, 14, [], None),
        (6.9, 7, [], None),
        (0.9, 7, [], 1),
    ],
)
def test_which_note(left: float, length: int, warned: list[int], due: int | None) -> None:
    now = at("2027-03-10")
    end = now + timedelta(days=left)
    plan = {"paid_until": end, "since": end - timedelta(days=length), "warned": warned}
    assert note_due(plan, now) == due


def test_without_plans_nothing_changes(app: FastAPI, owner: Owner) -> None:
    before = limits(app, owner)
    assert go_round(app, owner, datetime.now(UTC) + timedelta(days=999)) == {
        "begun": 0, "told": 0, "stopped": 0,
    }  # fmt: skip
    assert limits(app, owner) == before
    found = seen(owner)
    assert (found["state"], found["offers"], found["payments"]) == ("none", [], [])


def test_writing_plans(inside: Owner, owner: Owner) -> None:
    for wrong in (
        {**PAID, "price_minor": 0},
        {**PAID, "currency": "usd"},
        {**PAID, "months": 13},
        {**PAID, "free_days": 5},
        {"name": "x", **LIMITS},
        {**PAID, "ai": -1},
    ):
        assert inside.post(f"{OP}/plans", wrong).status_code == 422, wrong
    assert inside.post(f"{OP}/plans", PAID).status_code == 201
    assert seen(owner)["offers"] == []  # nobody knows yet whom to pay
    plan = offer(inside, name="Big", price_minor=2999)
    assert [one["name"] for one in seen(owner)["offers"]] == ["Small", "Big"]
    # Only one free plan at a time, and it is never shown as something to buy.
    assert inside.post(f"{OP}/plans", FREE).status_code == 201
    assert code(inside.post(f"{OP}/plans", FREE)) == "one_free_plan"
    assert len(seen(owner)["offers"]) == 2
    path = f"{OP}/plans/{plan['id']}"
    assert inside.client.put(path, json=FREE).status_code == 404
    ended = inside.client.put(path, json={**PAID, "name": "Big", "state": "ended"})
    assert ended.status_code == 200
    assert code(send(owner, plan)) == "plan_ended"


def test_only_the_yes_of_the_operator_counts(app: FastAPI, inside: Owner, owner: Owner) -> None:
    plan = offer(inside)
    wrong = {**plan, "price_minor": 1}
    assert code(send(owner, wrong)) == "price_changed"
    assert send(owner, plan).status_code == 201
    assert code(send(owner, plan)) == "payment_waiting"
    assert seen(owner)["state"] == "none" and limits(app, owner)["ai"] != LIMITS["ai"]
    [asked] = inside.client.get(f"{OP}/plan-payments").json()
    assert (asked["email"], asked["reference"]) == (owner.email, "TX-12345")
    assert asked["should_say"] == seen(owner)["reason"] and not asked["used_before"]
    assert decide(inside, "refused").status_code == 422  # the owner reads why
    assert decide(inside, "refused", "Nothing has arrived.").status_code == 204
    assert seen(owner)["payments"][0]["why"] == "Nothing has arrived."
    assert send(owner, plan).status_code == 201
    [asked] = inside.client.get(f"{OP}/plan-payments").json()
    assert asked["used_before"]
    path = f"{OP}/plan-payments/{asked['id']}"
    assert inside.post(path, {"decision": "confirmed"}).status_code == 204
    until = seen(owner)["paid_until"]
    assert code(inside.post(path, {"decision": "confirmed"})) == "decided_already"
    assert (seen(owner)["state"], seen(owner)["paid_until"]) == ("runs", until)
    assert limits(app, owner) == LIMITS


def test_what_was_agreed_stays(app: FastAPI, inside: Owner, owner: Owner) -> None:
    plan = offer(inside)
    buy(inside, owner, plan)
    path = f"{OP}/plans/{plan['id']}"
    dearer = {**PAID, "price_minor": 5000, "ai": 1}
    assert inside.client.put(path, json=dearer).status_code == 200
    assert limits(app, owner)["ai"] == 50 and seen(owner)["payments"][0]["price_minor"] == 999
    # A smaller plan, paid early, takes nothing away before the paid time is over.
    first = datetime.fromisoformat(seen(owner)["paid_until"])
    buy(inside, owner, {**plan, "price_minor": 5000})
    assert datetime.fromisoformat(seen(owner)["paid_until"]) == add_months(first, 1)
    assert limits(app, owner)["ai"] == 50

    async def later() -> None:
        change = {"plan.before.until": datetime.now(UTC) - timedelta(seconds=1)}
        await owner.db["users"].update_one({"_id": owner.id}, {"$set": change})

    owner.call(later)
    assert limits(app, owner)["ai"] == 1
    # What the operator set for this person wins over the plan.
    own = inside.client.put(f"{OP}/accounts/{owner.id}/limits", json={"ai": 77})
    assert own.status_code == 200 and limits(app, owner)["ai"] == 77


def test_trying_it_once(app: FastAPI, inside: Owner, owner: Owner) -> None:
    assert inside.post(f"{OP}/plans", FREE).status_code == 201
    assert go_round(app, owner)["begun"] == 1  # and not the operator
    assert (seen(owner)["name"], limits(app, owner)["ai"]) == ("Try it", 5)
    assert go_round(app, owner)["begun"] == 0
    assert seen(inside)["state"] == "none"


def test_the_end_and_the_way_back(app: FastAPI, inside: Owner, owner: Owner) -> None:
    app.state.settings.mail_provider = "pretend"
    plan = offer(inside)
    buy(inside, owner, plan)
    shop, hidden = owner.add_store("Bee"), owner.add_store("Ant", online=False)
    byhand = owner.add_store("Cat")
    assert owner.post(f"{byhand.path}/offline").status_code == 200

    async def kinds() -> list[str]:
        found = await owner.db["messages"].find({"user_id": owner.id}).to_list()
        return [one["kind"] for one in found if one["kind"].startswith("plan_")]

    ends(owner, 13)
    assert [go_round(app, owner)["told"], go_round(app, owner)["told"]] == [1, 0]
    ends(owner, -13)
    assert go_round(app, owner) == {"begun": 0, "told": 1, "stopped": 0}
    assert seen(owner)["state"] == "late" and owner.record(shop).get("closed_for", []) == []
    assert owner.client.get(f"{API}/notes").json()["plan"]["state"] == "late"

    # While a payment waits for the operator, nothing goes offline.
    ends(owner, -15)
    assert send(owner, plan).status_code == 201
    assert go_round(app, owner)["stopped"] == 0
    assert decide(inside, "refused", "Nothing has arrived.").status_code == 204
    assert go_round(app, owner)["stopped"] == 1 and go_round(app, owner)["stopped"] == 0
    assert owner.record(shop)["closed_for"] == ["unpaid"]
    assert owner.record(byhand)["closed_for"] == ["owner", "unpaid"]
    assert owner.record(hidden).get("closed_for", []) == []
    assert set(limits(app, owner).values()) == {0}
    assert code(owner.post(f"{shop.path}/online")) == "unpaid"
    assert code(owner.post(f"{API}/workspaces", {"name": "Another"})) == "limit_reached"

    buy(inside, owner, plan)
    assert owner.record(shop)["closed_for"] == []
    assert owner.record(byhand)["closed_for"] == ["owner"]  # only what the end had closed
    paid = datetime.fromisoformat(seen(owner)["paid_until"])
    assert paid > datetime.now(UTC) + timedelta(days=27)
    assert owner.call(kinds) == [
        "plan_confirmed", "plan_ends", "plan_late", "plan_refused", "plan_stopped",
        "plan_confirmed",
    ]  # fmt: skip


def test_a_payment_in_the_last_moment(app: FastAPI, inside: Owner, owner: Owner) -> None:
    """The plan was paid after the timer had read it."""
    buy(inside, owner, offer(inside))
    shop = owner.add_store("Bee")
    old = datetime.now(UTC) - timedelta(days=15)
    assert owner.call(PlanData(owner.db).stop, owner.id, old, False) is False
    assert owner.record(shop)["closed_for"] == [] and seen(owner)["state"] == "runs"


def test_payments_are_private(inside: Owner, owner: Owner, app: FastAPI, client: Any) -> None:
    plan = offer(inside)
    buy(inside, owner, plan)
    assert client.get(PLAN).status_code == 401
    assert seen(inside)["payments"] == []
    assert code(send(inside, plan)) == "yourself"
    assert send(owner, plan, "no number!").status_code == 422
    got = owner.post(f"{API}/account/download", {"password": PASSWORD})
    assert got.status_code == 200, got.text
    data = zipfile.ZipFile(io.BytesIO(got.content)).read("data.json").decode()
    assert "TX-12345" in data
