"""Sums compared with 100 examples that were calculated by hand (006, NFR-505)."""

import random
from datetime import UTC, datetime, timedelta
from fractions import Fraction

import pytest

from store_builder.commerce.sums import (
    Item,
    Taxed,
    add_up,
    code_takes,
    lower,
    part_of,
    price_now,
    share,
    tax_inside,
    taxes,
)

# amount, whole percent, result
PARTS = [
    (1000, 10, 100), (1000, 25, 250), (999, 10, 100), (995, 10, 100), (994, 10, 99),
    (1, 50, 1), (1, 49, 0), (3, 50, 2), (5, 10, 1), (4, 10, 0), (0, 90, 0), (1250, 15, 188),
    (1249, 15, 187), (333, 33, 110), (100, 1, 1), (50, 1, 1), (49, 1, 0), (12345, 90, 11111),
    (100_000_000, 90, 90_000_000), (199, 50, 100),
]  # fmt: skip
# sum with the tax, rate in hundredths of a percent, the tax inside
TAXES = [
    (1050, 500, 50), (105, 500, 5), (100, 500, 5), (10, 500, 0), (11, 500, 1), (1100, 1000, 100),
    (1000, 1000, 91), (999, 1000, 91), (1160, 1600, 160), (1000, 1600, 138), (1190, 1900, 190),
    (1000, 1900, 160), (1200, 2000, 200), (1000, 2000, 167), (1, 2000, 0), (3, 2000, 1),
    (1500, 5000, 500), (1000, 5000, 333), (2, 5000, 1), (1, 5000, 0), (1000, 0, 0), (0, 1900, 0),
    (1075, 750, 75), (1000, 750, 70), (100_000, 1, 10), (10_001, 1, 1), (2550, 200, 50),
    (1000, 200, 20), (107, 700, 7), (1000, 700, 65),
]  # fmt: skip
# amount, weights, parts
SHARES = [
    (100, [1, 1], [50, 50]), (100, [1, 1, 1], [34, 33, 33]), (200, [1, 1, 1], [67, 67, 66]),
    (10, [3, 7], [3, 7]), (1, [5, 5], [1, 0]), (0, [5, 5], [0, 0]), (7, [2, 0, 5], [2, 0, 5]),
    (100, [1, 2], [33, 67]), (5, [1000, 1], [5, 0]), (99, [50, 30, 20], [49, 30, 20]),
    (3, [0, 0], [0, 0]), (12, [12], [12]),
]  # fmt: skip
# price, kind, value, the lower price
LOWERED = [
    (1000, "percent", 20, 800), (999, "percent", 20, 799), (1, "percent", 90, 1),
    (10, "percent", 90, 1), (1999, "percent", 50, 999), (0, "percent", 50, 0),
    (1000, "sum", 250, 750), (1000, "sum", 999, 1), (1000, "sum", 1000, 1), (500, "sum", 900, 1),
    (3, "percent", 1, 3), (1250, "percent", 33, 837),
]  # fmt: skip
# products together, kind, value, what the code takes off
CODES = [
    (5000, "percent", 10, 500), (4995, "percent", 10, 500), (4994, "percent", 10, 499),
    (300, "sum", 500, 300), (500, "sum", 500, 500), (501, "sum", 500, 500),
    (0, "sum", 500, 0), (1, "percent", 10, 0),
]  # fmt: skip
# lines (price, pieces, without tax), code, delivery, rate: discount, total, taxes
P10, S5 = {"kind": "percent", "value": 10}, {"kind": "sum", "value": 500}
ORDERS = [
    ([(1000, 2, False)], None, 0, 0, 0, 2000, []),
    ([(1000, 2, False)], None, 300, 0, 0, 2300, []),
    ([(1000, 2, False)], P10, 300, 0, 200, 2100, []),
    ([(1050, 1, False)], None, 0, 500, 0, 1050, [(500, 1050, 50)]),
    ([(1000, 1, False)], None, 50, 500, 0, 1050, [(500, 1050, 50)]),
    ([(1000, 1, True)], None, 0, 500, 0, 1000, [(0, 1000, 0)]),
    ([(1000, 1, True)], None, 105, 500, 0, 1105, [(500, 105, 5), (0, 1000, 0)]),
    ([(1000, 1, False), (1000, 1, True)], S5, 0, 500, 500, 1500, [(500, 750, 36), (0, 750, 0)]),
    ([(1000, 1, False), (500, 2, True)], P10, 200, 1000, 200, 2000,
     [(1000, 1100, 100), (0, 900, 0)]),
    ([(333, 3, False)], P10, 0, 1600, 100, 899, [(1600, 899, 124)]),
    ([(300, 1, False)], S5, 100, 1000, 300, 100, [(1000, 100, 9)]),
    ([(300, 1, False)], S5, 0, 1000, 300, 0, []),
    ([(100, 1, False), (100, 1, False), (100, 1, True)], {"kind": "sum", "value": 100}, 0, 2000,
     100, 200, [(2000, 133, 22), (0, 67, 0)]),
    ([(7, 3, False), (11, 1, True)], P10, 5, 5000, 3, 34, [(5000, 24, 8), (0, 10, 0)]),
    ([(150_000, 20, False)], P10, 25_000, 500, 300_000, 2_725_000, [(500, 2_725_000, 129_762)]),
    ([(1, 1, False)], P10, 0, 500, 0, 1, [(500, 1, 0)]),
    ([(995, 1, False), (5, 1, False)], P10, 0, 1900, 100, 900, [(1900, 900, 144)]),
    ([(2500, 4, True)], P10, 1000, 1500, 1000, 10_000, [(1500, 1000, 130), (0, 9000, 0)]),
]  # fmt: skip


def test_there_are_a_hundred() -> None:
    assert sum(map(len, (PARTS, TAXES, SHARES, LOWERED, CODES, ORDERS))) == 100


def test_parts_taxes_and_shares() -> None:
    assert [part_of(a, p) for a, p, _ in PARTS] == [one[-1] for one in PARTS]
    assert [tax_inside(a, r) for a, r, _ in TAXES] == [one[-1] for one in TAXES]
    assert [share(a, w) for a, w, _ in SHARES] == [one[-1] for one in SHARES]


def test_lowered_prices_and_codes() -> None:
    given = [lower(p, {"kind": k, "value": v}) for p, k, v, _ in LOWERED]
    assert given == [one[-1] for one in LOWERED]
    taken = [code_takes(goods, {"kind": k, "value": v}) for goods, k, v, _ in CODES]
    assert taken == [one[-1] for one in CODES]


@pytest.mark.parametrize("example", ORDERS)
def test_whole_orders(example: tuple) -> None:
    lines, code, delivery, rate, discount, total, wanted = example
    items = [Item(*one) for one in lines]
    sums = add_up(items, code, delivery)
    assert (sums.discount, sums.total) == (discount, total)
    assert taxes(items, sums, rate) == [Taxed(*one) for one in wanted]


def test_it_begins_and_ends_by_itself() -> None:
    begins = datetime(2027, 3, 1, tzinfo=UTC)
    lowered = {"kind": "percent", "value": 50, "begins": begins, "ends": begins + timedelta(days=1)}
    moments = {-1: 1000, 0: 500, 86_399: 500, 86_400: 1000}
    for seconds, price in moments.items():
        assert price_now(1000, lowered, begins + timedelta(seconds=seconds)) == price
    assert price_now(1000, None, begins) == 1000


def test_everything_always_adds_up() -> None:
    """Thousands of invented orders, compared with exact fractions."""
    chance = random.Random(6)  # noqa: S311 (only for examples)
    for _ in range(3_000):
        items = [
            Item(chance.randint(0, 100_000), chance.randint(1, 20), chance.random() < 0.3)
            for _ in range(chance.randint(1, 12))
        ]
        kind = chance.choice(["percent", "sum"])
        value = chance.randint(1, 90) if kind == "percent" else chance.randint(1, 500_000)
        delivery, rate = chance.randint(0, 5_000), chance.randint(1, 5_000)
        sums = add_up(items, {"kind": kind, "value": value}, delivery)
        lines = [one.unit * one.quantity for one in items]
        assert sum(sums.shares) == sums.discount <= sums.goods == sum(lines)
        assert all(0 <= part <= line for part, line in zip(sums.shares, lines, strict=True))
        assert sums.total == sums.goods - sums.discount + delivery >= 0
        found = taxes(items, sums, rate)
        assert sum(one.amount for one in found) == sums.total
        for one in found:
            exact = Fraction(one.amount * one.rate, 10_000 + one.rate)
            assert abs(exact - one.tax) <= Fraction(1, 2)
