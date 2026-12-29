"""The book of money for servers, also in 1,000 random orders (010, FR-902, FR-904, SC-901)."""

import random
from datetime import UTC, datetime

import pytest

from store_builder.hosting.limits import NEEDED, grace_days, missing
from store_builder.hosting.money import Book, NotEnough, share_of

NOW = datetime(2027, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    ("price", "share", "brings"),
    [(999, 50, 499), (999, 100, 999), (999, 70, 699), (1, 50, 0), (3_000, 33, 990)],
)
def test_the_share_is_rounded_down(price: int, share: int, brings: int) -> None:
    assert share_of(price, share) == brings


@pytest.mark.parametrize("share", [0, -1, 101])
def test_no_other_share(share: int) -> None:
    with pytest.raises(ValueError, match="1 to 100"):
        share_of(999, share)


def test_from_a_payment_to_a_server() -> None:
    book = Book(NOW)
    book.earn(6_000, "in:1")
    book.reserve(5_400, "reserve:1")
    assert (book.free, book.reserved) == (600, 5_400)
    held = book.spend(1_088, "spend:1:1", 5_400)  # the first period is cheaper
    assert (held, book.free, book.reserved) == (4_312, 600, 4_312)
    book.release(held, "free:1")
    assert (book.free, book.reserved) == (4_912, 0)
    assert [one["what"] for one in book.entries] == ["in", "reserved", "spent", "freed"]
    assert [one["turn"] for one in book.entries] == [1, 2, 3, 4]


def test_never_more_than_there_is() -> None:
    book = Book(NOW, free=100)
    with pytest.raises(NotEnough) as short:
        book.reserve(101, "reserve:1")
    assert (short.value.needed, short.value.free) == (101, 100)
    assert (book.free, book.reserved, book.entries) == (100, 0, [])


def test_money_that_goes_back_after_it_was_used() -> None:
    book = Book(NOW)
    book.earn(1_000, "in:1")
    book.reserve(1_000, "reserve:1")
    book.back(1_000, "back:1")
    assert book.free == -1_000
    with pytest.raises(NotEnough):
        book.reserve(1, "reserve:2")
    book.earn(1_000, "in:2")  # balanced, and still nothing is free
    with pytest.raises(NotEnough):
        book.reserve(1, "reserve:2")


def test_a_bill_that_is_too_high_is_not_hidden() -> None:
    book = Book(NOW, free=50, reserved=1_000)
    assert book.spend(1_200, "spend:1:1", 1_000) == 0
    assert (book.free, book.reserved) == (-150, 0)


@pytest.mark.parametrize("amount", [0, -5])
def test_nothing_is_no_change(amount: int) -> None:
    book = Book(NOW, free=100, reserved=100)
    for act in (
        lambda: book.earn(amount, "k"),
        lambda: book.reserve(amount, "k"),
        lambda: book.release(amount, "k"),
        lambda: book.spend(amount, "k", 100),
        lambda: book.back(amount, "k"),
    ):
        with pytest.raises(ValueError, match="at least one cent"):
            act()
    assert (book.free, book.reserved, book.entries) == (100, 100, [])


def test_a_thousand_random_orders() -> None:
    """Whatever happens, the sums are what the list says, and money is never used twice."""
    chance = random.Random(10)  # noqa: S311 (the same orders each time)
    for _ in range(1_000):
        book, held, came, gone = Book(NOW), dict[int, int](), 0, 0
        for step in range(chance.randint(5, 40)):
            what, amount = chance.choice("eersfb"), chance.randint(1, 5_000)
            before = book.free
            if what == "e":
                book.earn(amount, f"in:{step}")
                came += amount
            elif what == "r":
                try:
                    book.reserve(amount, f"reserve:{step}")
                except NotEnough:
                    assert book.free == before < amount
                else:
                    held[step] = amount
                    assert book.free >= 0
            elif what == "b":
                book.back(amount, f"back:{step}")
                came -= amount
            elif held:
                order = chance.choice(list(held))
                if what == "s":
                    paid = chance.randint(1, held[order])  # never above what was reserved
                    held[order] = book.spend(paid, f"spend:{step}", held[order])
                    gone += paid
                else:
                    book.release(held[order], f"free:{step}")
                    held[order] = 0
                if not held[order]:
                    del held[order]
            assert book.reserved == sum(held.values())
            assert book.free + book.reserved + gone == came
        assert [one["turn"] for one in book.entries] == list(range(1, len(book.entries) + 1))
        if book.entries:
            assert book.entries[-1]["free_after"] == book.free


def test_every_decision_is_needed() -> None:
    """BD-FIN-001 and BD-INF-001: a missing decision is never replaced by a guess."""
    chosen = {"share": 50, "tax": 0, "highest_price": 2_000, "highest_month": 4_000,
              "allowed": [{"item_id": "a"}], "most_places": 6}  # fmt: skip
    assert missing({}) == list(NEEDED) and missing(chosen) == []
    for name in NEEDED:
        assert missing({**chosen, name: None}) == [name]
    assert missing({**chosen, "allowed": []}) == ["allowed"]


def test_the_grace_period() -> None:
    assert grace_days({}) == 14 and grace_days({"grace_days": 0}) == 0
    assert grace_days({"grace_days": 3}) == 3
