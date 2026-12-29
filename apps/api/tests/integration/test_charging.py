"""Nobody pays for work that did not succeed because of us, and nobody pays twice (008, US3)."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from store_builder.core.database import (
    OWN_FAILURES,
    CreditData,
    Database,
    RetentionData,
    StoreData,
    UsageData,
)
from store_builder.core.errors import AppError
from store_builder.credits.prices import FIRST
from store_builder.jobs.queue import FAILURES, enqueue
from store_builder.usage.limits import Needs
from tests.crediting import begin, end, give_plan, left, switch_on

WORKED = {"calls": 2, "input_tokens": 100}


@pytest.fixture
async def who(app_db: Database) -> UUID:
    """An owner with 300 credits, after the day on which credits begin."""
    account = uuid4()
    await app_db["users"].insert_one(
        {"_id": account, "email": "amina@example.com", "password_hash": "x" * 20,
         "created_at": datetime.now(UTC)}
    )  # fmt: skip
    await switch_on(app_db)
    await give_plan(app_db, account)
    return account


async def refused(database: Database, who: UUID, **more: Any) -> str:
    with pytest.raises(AppError) as found:
        await begin(database, who, **more)
    assert await database["credit_changes"].count_documents({"what": "held"}) == 0
    return found.value.body.code


async def listed(database: Database, who: UUID) -> list[tuple[str, int]]:
    found = database["credit_changes"].find({"account_id": who, "what": {"$ne": "month"}})
    return [(one["what"], one["amount"]) for one in await found.sort("turn", 1).to_list()]


async def test_held_when_it_begins(app_db: Database, who: UUID) -> None:
    store, job = await begin(app_db, who)
    assert await left(app_db, who) == 288
    entry = await app_db["credit_changes"].find_one({"what": "held"})
    assert entry is not None and entry["job_id"] == job["_id"]
    assert (entry["work"], entry["on_store"], entry["by"]) == ("edit_store", store.store_id, who)
    saved = await app_db["jobs"].find_one({"_id": job["_id"]})
    assert saved is not None and saved["reserved"]["credits"] == 12
    assert [one["amount"] for one in saved["reserved"]["purses"]] == [12]


@pytest.mark.parametrize(
    ("how", "used", "code", "rest"),
    [
        ("succeeded", WORKED, "", 288),
        ("succeeded", {}, "", 288),
        ("cancelled", {}, "", 300),
        ("cancelled", {"calls": 1}, "", 288),
        ("cancelled", {"images": 1}, "", 288),
        ("cancelled", {"searches": 5}, "", 288),
        *(("failed", WORKED, code, 300) for code in sorted(FAILURES)),
    ],
)
async def test_how_it_ends(
    app_db: Database, who: UUID, how: str, used: dict, code: str, rest: int
) -> None:
    store, job = await begin(app_db, who)
    await end(app_db, store, job, how, used, code)
    assert await left(app_db, who) == rest
    # Whoever stops in between looks again, and nothing happens twice.
    await store.settle(job["_id"])
    await RetentionData(app_db).settle_finished()
    assert await left(app_db, who) == rest
    assert await listed(app_db, who) == [("held", -12)] + [("back", 12)] * (rest == 300)
    assert await CreditData(app_db).wrong_sums() == []


async def test_own_failures_have_an_end(app_db: Database, who: UUID,
                                        monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    monkeypatch.setattr(UsageData, "FREE_FAILURES", 2)

    async def fail(code: str) -> int:
        store, job = await begin(app_db, who)
        await end(app_db, store, job, "failed", WORKED, code)
        return await left(app_db, who)

    assert "model_refused" in OWN_FAILURES
    assert [await fail("model_refused") for _ in range(3)] == [300, 300, 288]
    assert await fail("model_unavailable") == 288  # ours, so it is always free


async def test_twenty_at_once_with_credits_for_seven(app_db: Database, who: UUID) -> None:
    async def spend() -> None:
        now = datetime.now(UTC)
        await CreditData(app_db).change(
            who, now, "x", lambda book: book.remove(210, "x", why="Test")
        )

    await spend()
    done = await asyncio.gather(*(begin(app_db, who) for _ in range(20)), return_exceptions=True)
    assert sum(isinstance(one, tuple) for one in done) == 7
    assert {one.body.code for one in done if isinstance(one, AppError)} == {"no_credits"}
    assert await left(app_db, who) == 6 and await app_db["jobs"].count_documents({}) == 7


async def test_the_same_store_twice_at_once(app_db: Database, who: UUID) -> None:
    """A double click begins one piece of work, and holds its price once."""
    store_id = uuid4()
    both = (begin(app_db, who, store_id=store_id) for _ in range(5))
    done = await asyncio.gather(*both, return_exceptions=True)
    assert {one.body.code for one in done if isinstance(one, AppError)} == {"job_running"}
    assert await left(app_db, who) == 288


async def test_too_few(app_db: Database, who: UUID) -> None:
    now = datetime.now(UTC)
    await CreditData(app_db).change(who, now, "x", lambda book: book.remove(295, "x", why="Test"))
    with pytest.raises(AppError) as found:
        await begin(app_db, who)
    said = found.value.body
    assert said.code == "no_credits" and "12" in said.message and "5" in said.message
    assert "7" in said.next_action and said.work_saved
    # A helper learns no numbers of the owner.
    with pytest.raises(AppError) as found:
        await begin(app_db, who, by=uuid4())
    said = found.value.body
    assert said.code == "no_credits" and "owner" in said.next_action
    assert not any(letter.isdigit() for letter in said.message + said.next_action)
    assert await app_db["jobs"].count_documents({}) == 0


async def test_only_the_price_on_the_button(app_db: Database, who: UUID) -> None:
    for agreed in (None, 11, 13, 0):
        assert await refused(app_db, who, agreed=agreed) == "price_changed"
    assert await left(app_db, who) == 300


async def test_a_price_that_changes(app_db: Database, who: UUID) -> None:
    """What was agreed counts, also when it comes back."""
    store, job = await begin(app_db, who)
    now = datetime.now(UTC)
    new = {"_id": uuid4(), "begins": now, "created_at": now, "credits": {**FIRST, "edit_store": 20}}
    later = {**new, "_id": uuid4(), "begins": now + timedelta(days=7), "credits": {}}
    await app_db["prices"].insert_many([new, later])
    await end(app_db, store, job, "failed", WORKED)
    assert await left(app_db, who) == 300
    with pytest.raises(AppError) as found:
        await begin(app_db, who, agreed=12)
    assert found.value.body.code == "price_changed"
    await begin(app_db, who, agreed=20)
    assert await left(app_db, who) == 280


async def test_each_picture_has_its_price(app_db: Database, who: UUID) -> None:
    await begin(app_db, who, kind="create_missing_images", agreed=4, needs=Needs(pictures=4))
    assert await left(app_db, who) == 296


async def test_free_work(app_db: Database, who: UUID) -> None:
    await begin(app_db, who, kind="update_store", agreed=None)
    assert await left(app_db, who) == 300


async def test_bought_ones_wait_without_a_plan(app_db: Database, who: UUID) -> None:
    now = datetime.now(UTC)
    add = {"plan.paid_until": now - timedelta(seconds=1)}
    await app_db["users"].update_one({"_id": who}, {"$set": add})
    assert await refused(app_db, who) == "no_plan"
    assert await left(app_db, who) == 300
    await app_db["users"].update_one({"_id": who}, {"$unset": {"plan": 1}})
    assert await refused(app_db, who) == "no_plan"


async def test_the_old_limits_are_over(app_db: Database, who: UUID) -> None:
    """After the day, AI work is only a question of credits. It is still counted."""
    await app_db["usage"].insert_one(
        {"_id": uuid4(), "account_id": who, "month": f"{datetime.now(UTC):%Y-%m}",
         "ai": 30, "searches": 100, "pictures": 60, "turn": 0}
    )  # fmt: skip
    _, job = await begin(app_db, who, kind="search_products", agreed=10)
    assert job["reserved"]["searches"] == 30
    assert await left(app_db, who) == 290


async def test_before_the_day_nothing_is_different(app_db: Database, who: UUID) -> None:
    await switch_on(app_db, datetime.now(UTC) + timedelta(days=30))
    assert await CreditData(app_db).prices(datetime.now(UTC)) is None
    _, job = await begin(app_db, who, agreed=None)
    assert "credits" not in job["reserved"] and await left(app_db, who) == 300


@pytest.mark.parametrize("where", ["purses", "reserved"])
async def test_a_stop_while_it_begins(app_db: Database, who: UUID, where: str,
                                      monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    """No work without its credits, and no credits without their work."""

    async def stops(*_: Any, **__: Any) -> None:
        raise RuntimeError("the program stops")

    name = "_save_purses" if where == "purses" else "_note_purses"
    with monkeypatch.context() as patch:
        patch.setattr(CreditData, name, stops)
        with pytest.raises(RuntimeError):
            await begin(app_db, who)
    assert await left(app_db, who) == 300 and await app_db["jobs"].count_documents({}) == 0


async def test_a_stop_while_it_ends(app_db: Database, who: UUID,
                                    monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    store, job = await begin(app_db, who)

    async def stops(*_: Any, **__: Any) -> None:
        raise RuntimeError("the program stops")

    with monkeypatch.context() as patch:
        patch.setattr(CreditData, "_save_purses", stops)
        with pytest.raises(RuntimeError):
            await end(app_db, store, job, "failed", WORKED)
    assert await left(app_db, who) == 288
    assert await RetentionData(app_db).settle_finished() == 1  # the worker, within an hour
    assert await left(app_db, who) == 300


async def test_what_the_operator_reads(app_db: Database, who: UUID) -> None:
    """The page "Earnings" counts what was really charged."""
    for how, used in (("succeeded", WORKED), ("failed", WORKED), ("cancelled", {})):
        store, job = await begin(app_db, who)
        await end(app_db, store, job, how, used)
    found = await app_db["job_costs"].find().to_list()
    assert sorted((one["ended"], one["credits"]) for one in found) == [
        ("cancelled", 0), ("failed", 0), ("succeeded", 12),
    ]  # fmt: skip


async def test_without_limits_nothing_is_held(app_db: Database, who: UUID) -> None:
    """The operator's own work."""
    await enqueue(StoreData(app_db, uuid4()), "edit_store", 1, who)
    assert await left(app_db, who) == 300
