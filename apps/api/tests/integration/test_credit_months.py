"""The credits of a plan, month after month (008, FR-708)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI

from store_builder.accounts.activation import confirm_by_hand
from store_builder.accounts.plans import add_months
from store_builder.core.database import CreditData, PlanData, SignData
from store_builder.credits.keeping import look
from tests.filled import Owner
from tests.integration.test_operator import boss, inside, owner, secret
from tests.integration.test_plans import buy, offer, send
from tests.paying import Paying, paying


def with_credits(owner: Owner, plan: dict, credits: int) -> dict:
    """The operator cannot type credits yet (T775), so they are written into the database."""

    async def write() -> None:
        same = {"_id": UUID(plan["id"])}
        await owner.db["plans"].update_one(same, {"$set": {"credits": credits}})

    owner.call(write)
    return plan


def small(inside: Owner, owner: Owner, credits: int = 300, **more: Any) -> dict:
    return with_credits(owner, offer(inside, **more), credits)


def read(owner: Owner, now: datetime | None = None) -> Any:
    return owner.call(CreditData(owner.db).read, owner.id, now or datetime.now(UTC))


def months(owner: Owner) -> list[dict]:
    async def go() -> list[dict]:
        return await owner.db["credit_months"].find().sort("begins", 1).to_list()

    return owner.call(go)


def listed(owner: Owner) -> list[tuple[str, int]]:
    async def go() -> list[dict]:
        return await owner.db["credit_changes"].find().sort("turn", 1).to_list()

    return [(one["what"], one["amount"]) for one in owner.call(go)]


def plan_of(owner: Owner) -> dict:
    found: dict = owner.call(PlanData(owner.db).of, owner.id)
    return found


def confirm(app: FastAPI, owner: Owner, plan: dict, now: datetime, reference: str) -> dict:
    """Pays by hand, and is confirmed at that moment."""
    assert send(owner, plan, reference).status_code == 201

    async def go() -> Any:
        data = PlanData(owner.db)
        [one] = await data.waiting_payments()
        return await confirm_by_hand(data, app.state.settings, one["id"], now)

    done: dict = owner.call(go)
    assert done is not None
    return done


def test_the_first_month_is_there_at_once(inside: Owner, owner: Owner) -> None:
    buy(inside, owner, small(inside, owner))
    assert read(owner).left == 300 and listed(owner) == [("month", 300)]
    [month] = months(owner)
    assert month["opened"] and month["ends"] == plan_of(owner)["paid_until"]
    assert plan_of(owner)["credits"] == 300


def test_a_plan_without_credits_writes_nothing(inside: Owner, owner: Owner) -> None:
    """As all plans are today."""
    buy(inside, owner, offer(inside))
    assert months(owner) == [] and listed(owner) == [] and read(owner).left == 0
    assert "credits" not in plan_of(owner)


def test_three_months_one_after_the_other(app: FastAPI, inside: Owner, owner: Owner) -> None:
    now = datetime(2027, 1, 31, 9, tzinfo=UTC)
    confirm(app, owner, small(inside, owner, months=3), now, "TX-1111")
    assert len(months(owner)) == 3
    assert [read(owner, add_months(now, n)).left for n in range(4)] == [300, 300, 300, 0]
    assert listed(owner) == [("month", 300), ("ended", -300)] * 3
    assert owner.call(CreditData(owner.db).wrong_sums) == []


def test_the_last_moment_of_a_month(app: FastAPI, inside: Owner, owner: Owner) -> None:
    now = datetime(2027, 1, 31, 9, tzinfo=UTC)
    confirm(app, owner, small(inside, owner, months=2), now, "TX-1111")
    end = datetime(2027, 2, 28, 9, tzinfo=UTC)
    [purse] = read(owner, end - timedelta(seconds=1)).purses
    assert purse["until"] == end
    [purse] = read(owner, end).purses
    assert purse["left"] == 300 and purse["until"] == datetime(2027, 3, 31, 9, tzinfo=UTC)


def test_paid_early_waits_for_its_month(app: FastAPI, inside: Owner, owner: Owner) -> None:
    now = datetime(2027, 3, 1, tzinfo=UTC)
    plan = small(inside, owner)
    confirm(app, owner, plan, now, "TX-1111")
    confirm(app, owner, plan, now + timedelta(days=5), "TX-2222")
    assert read(owner, now + timedelta(days=5)).left == 300
    assert read(owner, datetime(2027, 4, 1, tzinfo=UTC)).left == 300
    assert plan_of(owner)["paid_until"] == months(owner)[-1]["ends"]


def test_a_bigger_plan_begins_at_once(app: FastAPI, inside: Owner, owner: Owner) -> None:
    now = datetime(2027, 3, 1, tzinfo=UTC)
    confirm(app, owner, small(inside, owner), now, "TX-1111")
    big = small(inside, owner, 1_000, name="Pro", price_minor=2_499)
    confirm(app, owner, big, now + timedelta(days=5), "TX-2222")
    assert read(owner, now + timedelta(days=5)).left == 1_300
    assert read(owner, datetime(2027, 4, 1, tzinfo=UTC)).left == 1_000  # the old month is over
    assert read(owner, datetime(2027, 5, 1, tzinfo=UTC)).left == 0
    assert plan_of(owner)["paid_until"] == datetime(2027, 5, 1, tzinfo=UTC)


def test_a_smaller_plan_waits(app: FastAPI, inside: Owner, owner: Owner) -> None:
    now = datetime(2027, 3, 1, tzinfo=UTC)
    big = small(inside, owner, 1_000, name="Pro", price_minor=2_499)
    confirm(app, owner, big, now, "TX-1111")
    confirm(app, owner, small(inside, owner), now + timedelta(days=5), "TX-2222")
    assert read(owner, now + timedelta(days=5)).left == 1_000
    assert read(owner, datetime(2027, 4, 1, tzinfo=UTC)).left == 300


def test_late(app: FastAPI, inside: Owner, owner: Owner) -> None:
    now = datetime(2027, 3, 1, tzinfo=UTC)
    plan = small(inside, owner)
    confirm(app, owner, plan, now, "TX-1111")
    late = datetime(2027, 4, 6, tzinfo=UTC)
    confirm(app, owner, plan, late, "TX-2222")
    assert read(owner, late).left == 300
    [purse] = read(owner, late).purses
    assert purse["until"] == plan_of(owner)["paid_until"] == datetime(2027, 5, 1, tzinfo=UTC)


def test_the_timer_opens_what_is_due(app: FastAPI, inside: Owner, owner: Owner) -> None:
    now = datetime(2027, 3, 1, tzinfo=UTC)
    confirm(app, owner, small(inside, owner, months=2), now, "TX-1111")
    data, signs = CreditData(owner.db), SignData(owner.db)
    second = datetime(2027, 4, 1, tzinfo=UTC)
    assert owner.call(look, data, signs, second - timedelta(hours=1))["looked_at"] == 0
    for expected in (1, 0):
        assert owner.call(look, data, signs, second)["looked_at"] == expected
    assert [one["opened"] for one in months(owner)] == [True, True]
    assert owner.call(data.wrong_sums) == []


def test_paid_with_a_coin(paying: Paying) -> None:
    """The other way to pay begins its months in the same place, and once."""
    plan = with_credits(paying.owner, paying.plan(), 300)
    number = paying.open(plan)
    paying.service.becomes(number, "confirmed")
    for _ in range(3):
        paying.tell(number)
        paying.work()
    assert read(paying.owner).left == 300 and listed(paying.owner) == [("month", 300)]
    [payment] = paying.records("plan_payments")
    assert payment["credits"] == 300


def test_an_agreed_number_stays(app: FastAPI, inside: Owner, owner: Owner) -> None:
    """The operator changes the plan between paying and confirming."""
    plan = small(inside, owner)
    now = datetime(2027, 3, 1, tzinfo=UTC)
    assert send(owner, plan, "TX-1111").status_code == 201
    with_credits(owner, plan, 5)

    async def go() -> Any:
        data = PlanData(owner.db)
        [one] = await data.waiting_payments()
        return await confirm_by_hand(data, app.state.settings, one["id"], now)

    assert owner.call(go) and read(owner, now).left == 300


def test_a_stop_while_a_plan_begins(app: FastAPI, inside: Owner, owner: Owner,
                                    monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    """No plan without its credits, and no credits without their plan."""
    plan, now = small(inside, owner), datetime(2027, 3, 1, tzinfo=UTC)

    async def stops(*_: Any) -> None:
        raise RuntimeError("the program stops")

    with monkeypatch.context() as patch:
        patch.setattr(CreditData, "_save_purses", stops)
        with pytest.raises(RuntimeError):
            confirm(app, owner, plan, now, "TX-1111")
    assert plan_of(owner) is None and months(owner) == [] and listed(owner) == []
