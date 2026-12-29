"""Credits in purses with an end, by hand (008, FR-703, FR-705, FR-708, FR-709)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from store_builder.credits.months import months_of
from store_builder.credits.purses import Ledger, NoCredits, split

NOW = datetime(2027, 3, 10, 12, tzinfo=UTC)


def day(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def purse(kind: str, left: int, days: float) -> dict:
    until = NOW + timedelta(days=days)
    return {"id": uuid4(), "kind": kind, "left": left, "began": NOW, "until": until}


def ledger(*purses: dict) -> Ledger:
    return Ledger(uuid4(), NOW, list(purses))


def lefts(book: Ledger) -> list[int]:
    return [one["left"] for one in book.purses]


def test_monthly_first_and_then_what_ends_the_soonest() -> None:
    late, month, soon = purse("bought", 50, 300), purse("month", 10, 20), purse("given", 5, 2)
    book = ledger(late, month, soon)
    parts = book.hold(12, "hold:1")
    assert parts == [{"id": month["id"], "amount": 10}, {"id": soon["id"], "amount": 2}]
    assert lefts(book) == [50, 0, 3] and book.left == 53
    [entry] = book.entries
    assert (entry["what"], entry["amount"], entry["after"]) == ("held", -12, 53)


def test_two_months_at_once() -> None:
    later, sooner = purse("month", 10, 40), purse("month", 10, 5)
    assert ledger(later, sooner).hold(10, "x") == [{"id": sooner["id"], "amount": 10}]


def test_too_few_changes_nothing() -> None:
    book = ledger(purse("month", 5, 20), purse("bought", 6, 20))
    with pytest.raises(NoCredits) as found:
        book.hold(12, "x")
    assert (found.value.price, found.value.left) == (12, 11)
    assert lefts(book) == [5, 6] and book.entries == []


@pytest.mark.parametrize("amount", [0, -1])
def test_only_real_amounts(amount: int) -> None:
    book = ledger(purse("month", 5, 20))
    for act in (book.hold, book.remove):
        with pytest.raises(ValueError):
            act(amount, "x")
    with pytest.raises(ValueError):
        book.add("given", amount, NOW + timedelta(days=9), "x")


def test_back_into_the_same_purses() -> None:
    month, bought = purse("month", 10, 20), purse("bought", 5, 300)
    book = ledger(month, bought)
    book.back(book.hold(12, "hold:1"), "back:1")
    assert lefts(book) == [10, 5]
    assert [one["amount"] for one in book.entries] == [-12, 12]


def test_back_when_the_purse_has_ended() -> None:
    kept = purse("bought", 1, 300)
    book = ledger(kept)
    gone: list[dict] = [{"id": uuid4(), "amount": 9}, {"id": kept["id"], "amount": 3}]
    book.back(gone, "back:1")
    [_, new] = book.purses
    assert kept["left"] == 4 and (new["kind"], new["left"]) == ("given", 9)
    assert new["until"] == NOW + timedelta(days=7)
    assert [one["amount"] for one in book.entries] == [12]
    # More on the same day do not make more and more purses.
    book.back([{"id": uuid4(), "amount": 2}], "back:2")
    assert lefts(book) == [4, 11]


def test_an_end() -> None:
    over, empty, runs = purse("month", 7, 0), purse("month", 0, -1), purse("bought", 3, 1)
    book = ledger(over, empty, runs)
    book.end_over()
    assert book.purses == [runs]
    [entry] = book.entries
    assert (entry["what"], entry["amount"], entry["after"]) == ("ended", -7, 3)


def test_an_empty_purse_stays_until_its_end() -> None:
    """Or credits that come back would lose the end that they had."""
    one = purse("month", 5, 20)
    book = ledger(one)
    book.hold(5, "x")
    book.end_over()
    assert book.purses == [one]


def test_removing_never_goes_below_zero() -> None:
    book = ledger(purse("bought", 5, 20))
    with pytest.raises(NoCredits):
        book.remove(6, "x", why="By mistake")
    book.remove(5, "x", why="By mistake")
    assert book.left == 0 and book.entries[0]["why"] == "By mistake"


def test_the_entries_have_an_order() -> None:
    book = Ledger(uuid4(), NOW, [purse("month", 5, 20)], turn=4)
    book.hold(1, "a")
    book.hold(1, "b")
    assert [one["turn"] for one in book.entries] == [5, 6] and book.turn == 6


# Months. The payment, and then when each one begins and ends.

PAID = UUID(int=7)


def months(amount: int, count: int, start: str, old: int = 0, now: datetime = NOW) -> list[tuple]:
    found = months_of(PAID, uuid4(), amount, count, day(start), now, old)
    assert all(one["amount"] == amount and one["opened"] is False for one in found)
    return [(one["begins"], one["ends"]) for one in found]


def test_one_month_from_now() -> None:
    now = NOW.isoformat()[:19]
    assert months(300, 1, now) == [(NOW, day("2027-04-10T12:00"))]


def test_several_months_at_the_end_of_a_month() -> None:
    now = day("2027-01-31")
    assert months(300, 4, "2027-01-31", now=now) == [
        (now, day("2027-02-28")),
        (day("2027-02-28"), day("2027-03-31")),  # and not the 28th for ever
        (day("2027-03-31"), day("2027-04-30")),
        (day("2027-04-30"), day("2027-05-31")),
    ]


@pytest.mark.parametrize("amount", [300, 200])
def test_early_with_as_many_or_fewer(amount: int) -> None:
    assert months(amount, 2, "2027-03-20", old=300) == [
        (day("2027-03-20"), day("2027-04-20")),
        (day("2027-04-20"), day("2027-05-20")),
    ]


def test_early_with_more_begins_at_once() -> None:
    assert months(1000, 2, "2027-03-20", old=300) == [
        (NOW, day("2027-04-20")),
        (day("2027-04-20"), day("2027-05-20")),
    ]


def test_late_ends_with_the_paid_time() -> None:
    """The plan goes on from its old end, and so do its months."""
    assert months(300, 2, "2027-03-05", old=300) == [
        (NOW, day("2027-04-05")),
        (day("2027-04-05"), day("2027-05-05")),
    ]


def test_each_month_has_a_name_of_its_own() -> None:
    found = months_of(PAID, uuid4(), 300, 3, NOW, NOW, 0)
    assert [one["_id"] for one in found] == [f"{PAID}:0", f"{PAID}:1", f"{PAID}:2"]
    assert months_of(PAID, uuid4(), 0, 3, NOW, NOW, 0) == []


def test_a_part_goes_back_where_it_was_taken_last() -> None:
    taken = [{"id": "month", "amount": 10}, {"id": "bought", "amount": 5}]
    assert split(taken, 3) == (
        [taken[0], {"id": "bought", "amount": 2}],
        [{**taken[1], "amount": 3}],
    )
    kept, back = split(taken, 7)
    assert kept == [{"id": "month", "amount": 8}] and sum(one["amount"] for one in back) == 7
    assert split(taken, 15)[0] == [] and split(taken, 0) == (taken, [])
    with pytest.raises(ValueError, match="More cannot"):
        split(taken, 16)
