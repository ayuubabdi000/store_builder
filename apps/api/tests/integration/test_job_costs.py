"""The cost of finished work, and the operator's page about it (008, FR-713)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import CostData, StoreData
from store_builder.jobs.queue import ClaimedJob, JobQueueData, cancel, claim_next, enqueue
from store_builder.usage.limits import NORMAL, Allowance, Needs, month_of
from tests.filled import Owner
from tests.integration.test_operator import boss, inside, owner, secret
from tests.shop import API

OP = f"{API}/operator"
CHARGED = {"input": 1_000_000, "output": 2_000_000, "search": 1_000, "picture": 1_100}
WRITING = {"calls": 2, "input_tokens": 30_000, "output_tokens": 3_000}


@pytest.fixture(autouse=True)
def limits(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits = "on"
    yield
    app.state.settings.owner_limits = "off"


def charge(boss: Owner, **more: int) -> Any:
    return boss.client.put(f"{OP}/provider-costs", json={**CHARGED, **more})


def run(who: Owner, kind: str, usage: dict, how: str = "succeeded", *, paid: bool = True,
        settle: bool = True) -> Any:  # fmt: skip
    """One job from its start to its end, in a store of its own."""

    async def go() -> Any:
        store = StoreData(who.db, uuid4())
        if paid:
            store.allowance = Allowance(who.id, {**NORMAL, "ai": 1_000, "pictures": 1_000})
        needs = Needs(ai=1, pictures=usage.get("images", 0))
        made = await enqueue(store, kind, 1, who.id, needs=needs)
        change = {"$set": {"usage": usage}}
        if how == "cancelled":
            await who.db["jobs"].update_one({"_id": made["_id"]}, change)
            await cancel(store, made["_id"], who.id)
            return made["_id"]
        job = await claim_next(JobQueueData(who.db), timedelta(seconds=30))
        assert isinstance(job, ClaimedJob) and job.id == made["_id"]
        await who.db["jobs"].update_one({"_id": job.id}, change)
        if not settle:  # as if the program had stopped just then
            done = {"status": how, "finished_at": datetime.now(UTC)}
            await who.db["jobs"].update_one({"_id": job.id}, {"$set": done})
        else:
            await (job.succeed() if how == "succeeded" else job.fail("unexpected"))
        return job.id

    return who.call(go)


def entries(who: Owner) -> list[dict]:
    async def read() -> list[dict]:
        return await who.db["job_costs"].find().to_list()

    return who.call(read)


def earnings(boss: Owner, month: str = "") -> dict:
    answer = boss.client.get(f"{OP}/earnings", params={"month": month} if month else {})
    assert answer.status_code == 200, answer.text
    return answer.json()


def kind(boss: Owner, name: str) -> dict:
    return next(one for one in earnings(boss)["kinds"] if one["kind"] == name)


def test_twenty_pieces_of_work_by_hand(inside: Owner, owner: Owner) -> None:
    assert charge(inside).status_code == 200
    for number in range(8):
        run(owner, "edit_store", {**WRITING, "input_tokens": 10_000 * (number + 1)})
    for _ in range(6):
        run(owner, "create_image", {"images": 1})
    for _ in range(3):
        run(owner, "search_products", {"calls": 1, "input_tokens": 500, "searches": 30})
    run(owner, "edit_store", WRITING, "failed")
    run(owner, "edit_store", WRITING, "cancelled")
    run(owner, "edit_store", {}, "cancelled")

    seen = earnings(inside)
    # Design changes: 10,000 to 80,000 read and 3,000 written, then two with 30,000, and one with 0.
    changes = 360_000 + 8 * 6_000 + 2 * 36_000
    pictures, searches = 6 * 1_100, 3 * (500 + 30_000)
    assert seen["cost"] == changes + pictures + searches == 578_100
    assert seen["month"] == month_of(datetime.now(UTC)) and seen["without_cost"] == 0

    change = kind(inside, "edit_store")
    assert (change["count"], change["failed"], change["cost"]) == (11, 1, changes)
    assert change["highest"] == 86_000 and change["failed_cost"] == 36_000
    assert change["average"] == 43_636  # 480,000 : 11
    # Eight succeeded, and one was cancelled after it had asked the AI.
    assert change["credits"] == 9 * 12 and change["brings"] == 9 * 120_000
    assert change["most_text"] == 83_000 and change["price"] == 12
    assert kind(inside, "create_image")["credits"] == 6
    assert kind(inside, "search_products")["searches"] == 90
    assert len(entries(owner)) == 20


def test_a_later_price_changes_nothing_old(inside: Owner, owner: Owner) -> None:
    charge(inside)
    run(owner, "edit_store", WRITING)
    assert charge(inside, input=5_000_000).json()["input"] == 5_000_000
    assert kind(inside, "edit_store")["cost"] == 36_000
    run(owner, "edit_store", WRITING)
    assert kind(inside, "edit_store")["cost"] == 36_000 + 156_000
    notes = inside.client.get(f"{OP}/log").text
    assert notes.count("provider_costs_changed") == 2


def test_work_before_the_first_price_gets_a_cost_then(inside: Owner, owner: Owner) -> None:
    run(owner, "edit_store", WRITING)
    seen = earnings(inside)
    assert seen["provider"] is None and seen["without_cost"] == 1 and seen["cost"] == 0
    assert kind(inside, "edit_store")["average"] is None
    assert kind(inside, "edit_store")["average_text"] == 33_000
    charge(inside)
    seen = earnings(inside)
    assert seen["without_cost"] == 0 and seen["cost"] == 36_000


def test_work_that_nobody_pays_for_is_counted(inside: Owner) -> None:
    charge(inside)
    run(inside, "edit_store", WRITING, paid=False)
    one = kind(inside, "edit_store")
    assert (one["count"], one["cost"], one["credits"]) == (1, 36_000, 0)


def test_a_program_that_stopped(inside: Owner, owner: Owner) -> None:
    charge(inside)
    job_id = run(owner, "edit_store", WRITING, settle=False)
    assert entries(owner) == []

    async def later() -> list[int]:
        data = CostData(owner.db)
        return [await data.write_missing(datetime.now(UTC)) for _ in range(2)]

    assert owner.call(later) == [1, 0]
    assert [(one["_id"], one["cost"]) for one in entries(owner)] == [(job_id, 36_000)]


def test_a_broken_calculation_never_stops_work(owner: Owner, monkeypatch: Any) -> None:
    async def broken(*_: Any) -> None:
        raise RuntimeError("no")

    monkeypatch.setattr(CostData, "write", broken)
    job_id = run(owner, "edit_store", WRITING)

    async def read() -> Any:
        return await owner.db["jobs"].find_one({"_id": job_id})

    job = owner.call(read)
    assert job["status"] == "succeeded" and job["settled"] is True


def test_nobody_is_named(owner: Owner) -> None:
    run(owner, "edit_store", WRITING)
    text = str(entries(owner))
    assert str(owner.id) not in text and "store_id" not in text and "account" not in text


def test_money_of_a_month(inside: Owner, owner: Owner) -> None:
    charge(inside)
    run(owner, "edit_store", WRITING)
    now = datetime.now(UTC)
    limits = dict.fromkeys(NORMAL, 1)

    async def pay(price: int, currency: str, state: str, at: datetime) -> None:
        await owner.db["plan_payments"].insert_one(
            {
                "_id": uuid4(),
                "account_id": uuid4(),
                "plan_id": uuid4(),
                "name": "Small",
                "price_minor": price,
                "currency": currency,
                "months": 1,
                "limits": limits,
                "reference": "1",
                "state": state,
                "at": at,
                "decided_at": at,
            }
        )

    for one in (
        (999, "USD", "confirmed", now),
        (2_499, "USD", "confirmed", now),
        (500, "EUR", "confirmed", now),
        (700, "USD", "refused", now),
        (800, "USD", "confirmed", now - timedelta(days=40)),
    ):
        owner.call(pay, *one)
    seen = earnings(inside)
    assert seen["money"] == [{"currency": "EUR", "minor": 500}, {"currency": "USD", "minor": 3_498}]
    assert seen["left"] == 34_980_000 - 36_000


def test_another_month_is_empty(inside: Owner, owner: Owner) -> None:
    run(owner, "edit_store", WRITING)
    assert earnings(inside, "2025-12")["kinds"] == []
    for wrong in ("2025-13", "2025", "x", "1999-01"):
        assert inside.client.get(f"{OP}/earnings", params={"month": wrong}).status_code == 422


@pytest.mark.parametrize("wrong", [{"input": -1}, {"input": 1.5}, {"more": 1}, {"search": None}])
def test_wrong_prices(inside: Owner, wrong: dict) -> None:
    assert charge(inside, **wrong).status_code == 422


def test_owners_see_no_costs(app: FastAPI, client: TestClient, inside: Owner, owner: Owner) -> None:
    charge(inside)
    run(owner, "edit_store", WRITING)
    for path in ("earnings", "provider-costs"):
        assert owner.client.get(f"{OP}/{path}").status_code == 404
    assert owner.client.put(f"{OP}/provider-costs", json=CHARGED).status_code == 404
    assert "cost" not in owner.client.get(f"{API}/account").text
