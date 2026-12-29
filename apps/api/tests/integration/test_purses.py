"""Purses and the list of all changes, in the real database (008, FR-703 to FR-705, FR-708)."""

import asyncio
import random
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from store_builder.core.database import CreditData, Database, SignData
from store_builder.credits.keeping import look
from store_builder.credits.purses import Ledger, NoCredits

NOW = datetime(2027, 3, 10, 12, tzinfo=UTC)
LATER = NOW + timedelta(days=30)


@pytest.fixture
def data(app_db: Database) -> CreditData:
    return CreditData(app_db)


async def give(data: CreditData, who: UUID, amount: int, until: datetime = LATER,
               kind: str = "bought", now: datetime = NOW) -> str:  # fmt: skip
    key = f"given:{uuid4()}"
    await data.change(who, now, key, lambda book: book.add(kind, amount, until, key))
    return key


async def hold(data: CreditData, who: UUID, amount: int, name: str, now: datetime = NOW) -> Any:
    key = f"hold:{name}"
    return await data.change(who, now, key, lambda book: book.hold(amount, key))


async def left(data: CreditData, who: UUID, now: datetime = NOW) -> int:
    return (await data.read(who, now)).left


async def entries(database: Database, who: UUID) -> list[dict]:
    found = database["credit_changes"].find({"account_id": who})
    return await found.sort("turn", 1).to_list()


async def test_a_new_account_has_nothing(data: CreditData, app_db: Database) -> None:
    who = uuid4()
    assert await left(data, who) == 0
    with pytest.raises(NoCredits):
        await hold(data, who, 1, "a")
    assert await app_db["credits"].count_documents({}) == 0


async def test_the_same_thing_twice_counts_once(data: CreditData, app_db: Database) -> None:
    who = uuid4()
    for _ in range(3):
        await data.change(who, NOW, "b:1", lambda book: book.add("bought", 500, LATER, "b:1"))
    assert await left(data, who) == 500
    parts, again = await hold(data, who, 12, "a"), await hold(data, who, 12, "a")
    assert parts and again is None
    for _ in range(2):
        await data.change(who, NOW, "back:a", lambda book: book.back(parts, "back:a"))
    assert await left(data, who) == 500
    assert [one["what"] for one in await entries(app_db, who)] == ["bought", "held", "back"]


async def test_the_same_thing_twenty_times_at_once(data: CreditData) -> None:
    who = uuid4()
    await asyncio.gather(
        *(
            data.change(who, NOW, "b:1", lambda book: book.add("bought", 500, LATER, "b:1"))
            for _ in range(20)
        )
    )
    assert await left(data, who) == 500


async def test_twenty_at_once_with_credits_for_seven(data: CreditData, app_db: Database) -> None:
    who = uuid4()
    await give(data, who, 90)
    tries = (hold(data, who, 12, str(number)) for number in range(20))
    done = await asyncio.gather(*tries, return_exceptions=True)
    assert sum(isinstance(one, list) for one in done) == 7
    assert sum(isinstance(one, NoCredits) for one in done) == 13
    assert await left(data, who) == 6
    assert [one["turn"] for one in await entries(app_db, who)] == list(range(1, 9))


async def test_others_keep_theirs(data: CreditData, app_db: Database) -> None:
    one, other = uuid4(), uuid4()
    await give(data, one, 20)
    await give(data, other, 5)
    await hold(data, one, 15, "a")
    assert (await left(data, one), await left(data, other)) == (5, 5)
    assert len(await entries(app_db, other)) == 1


async def test_what_has_ended_is_written_down(data: CreditData, app_db: Database) -> None:
    who = uuid4()
    await give(data, who, 300, LATER, "month")
    await give(data, who, 50, LATER + timedelta(days=300))
    parts = await hold(data, who, 12, "a")
    assert await left(data, who, LATER) == 50
    # The work fails only now. Its month is over, so the credits get seven days.
    key = "back:a"
    await data.change(who, LATER, key, lambda book: book.back(parts, key))
    assert await left(data, who, LATER) == 62
    assert await left(data, who, LATER + timedelta(days=7)) == 50
    found = [(one["what"], one["amount"], one["after"]) for one in await entries(app_db, who)]
    assert found == [
        ("month", 300, 300), ("bought", 50, 350), ("held", -12, 338),
        ("ended", -288, 50), ("back", 12, 62), ("ended", -12, 50),
    ]  # fmt: skip


async def test_looking_writes_nothing(data: CreditData, app_db: Database) -> None:
    who = uuid4()
    await give(data, who, 10)
    before = await app_db["credits"].find_one({"_id": who})
    for _ in range(3):
        await left(data, who)
    assert await app_db["credits"].find_one({"_id": who}) == before


@pytest.mark.parametrize("step", ["changes", "purses"])
async def test_a_stop_after_each_step(
    data: CreditData, app_db: Database, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    """All of it is there, or nothing is."""
    who = uuid4()
    await give(data, who, 300, NOW + timedelta(days=1), "month")
    await give(data, who, 100)
    now = NOW + timedelta(days=2)  # so an end is written together with the hold
    before = await app_db["credits"].find_one({"_id": who}), await entries(app_db, who)

    real = getattr(CreditData, f"_save_{step}")

    async def stops(self: CreditData, *given: Any) -> None:
        await real(self, *given)
        raise RuntimeError("the program stops")

    with monkeypatch.context() as patch:
        patch.setattr(CreditData, f"_save_{step}", stops)
        with pytest.raises(RuntimeError):
            await hold(data, who, 12, "a", now)
    assert (await app_db["credits"].find_one({"_id": who}), await entries(app_db, who)) == before
    assert await hold(data, who, 12, "a", now)
    assert await left(data, who, now) == 88 and await data.wrong_sums() == []


async def test_a_thousand_mixed_changes(data: CreditData, app_db: Database) -> None:
    """In 50 rounds, with 20 at the same moment. Afterwards everything adds up."""
    chance = random.Random(8)  # noqa: S311
    people = [uuid4() for _ in range(3)]
    held: list[tuple[UUID, str, list[dict]]] = []
    now, done, refused = NOW, 0, 0

    async def one(number: int, moment: datetime) -> None:
        nonlocal refused
        who, name = chance.choice(people), str(number)
        what = chance.choice(["give", "hold", "hold", "hold", "back", "remove"])
        try:
            if what == "give":
                kind = chance.choice(["month", "bought", "given"])
                until = moment + timedelta(days=chance.randrange(1, 40))
                await give(data, who, chance.randrange(1, 200), until, kind, moment)
            elif what == "back" and held:
                owner, job, parts = held.pop()
                key = f"back:{job}"
                act: Callable[[Ledger], Any] = lambda book: book.back(parts, key)  # noqa: E731
                await asyncio.gather(*(data.change(owner, moment, key, act) for _ in range(2)))
            elif what == "remove":
                key, amount = f"removed:{name}", chance.randrange(1, 30)
                await data.change(
                    who, moment, key, lambda book: book.remove(amount, key, why="Test")
                )
            else:
                parts = await hold(data, who, chance.randrange(1, 40), name, moment)
                held.append((who, name, parts))
        except NoCredits:
            refused += 1

    for round_ in range(50):
        now += timedelta(hours=chance.randrange(30))
        await asyncio.gather(*(one(round_ * 20 + n, now) for n in range(20)))
        done += 20
    assert done == 1000 and 0 < refused < 700
    assert await data.wrong_sums() == []
    for who in people:
        found = await entries(app_db, who)
        assert len(found) > 100 and found[-1]["after"] >= 0
        assert sum(one["amount"] for one in found) == await left(data, who, now)
        assert min(one["after"] for one in found) >= 0


async def test_wrong_sums_are_found_and_not_corrected(data: CreditData, app_db: Database) -> None:
    fine, more, lost, alone = (uuid4() for _ in range(4))
    for who in (fine, more, lost, alone):
        await give(data, who, 100)
        await hold(data, who, 10, str(who))
    await app_db["credits"].update_one({"_id": more}, {"$inc": {"purses.0.left": 1}})
    await app_db["credit_changes"].delete_one({"account_id": lost, "what": "held"})
    await app_db["credits"].delete_one({"_id": alone})
    assert set(await data.wrong_sums()) == {more, lost, alone}
    assert (await app_db["credits"].find_one({"_id": more}))["purses"][0]["left"] == 91


async def test_the_timer(data: CreditData, app_db: Database) -> None:
    who, signs = uuid4(), SignData(app_db)
    await give(data, who, 100)
    assert await look(data, signs, NOW) == {"looked_at": 0, "wrong": 0}
    assert await look(data, signs, LATER) == {"looked_at": 1, "wrong": 0}
    assert [one["what"] for one in await entries(app_db, who)] == ["bought", "ended"]
    assert [one[2] for one in await signs.read() if one[0] == "credits"] == [[]]
    await app_db["credits"].update_one({"_id": who}, {"$inc": {"turn": 1}})
    assert (await look(data, signs, LATER))["wrong"] == 1
    assert [one[2] for one in await signs.read() if one[0] == "credits"] == [["credits"]]
