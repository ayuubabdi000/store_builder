"""What one piece costs, and what is left of its price (011, FR-1007 to FR-1012, SC-1002).

All sums were worked out by hand, and not with the program.
"""

from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest

from store_builder.marketplace.catalog import Rates, suggest_price
from store_builder.sourcing.costs import (
    Numbers,
    after_code,
    cost_of,
    first_order,
    suggested,
    with_tax,
    without_tax,
    worst,
)

RATES = Rates(
    "2026-12-29",
    {"USD": Decimal(1), "KES": Decimal(130), "CNY": Decimal(7), "EUR": Decimal("0.8")},
)
KILO: Any = (800, "USD")
FREE: Any = (0, "USD")


def numbers(kilo: Any = None, customs: int | None = None, tax: int = 0, **more: Any) -> Numbers:
    return Numbers(RATES, tax=tax, kilo=kilo, customs=customs, **more)


# supplier's price, grams, the store's numbers, the product's own, store's currency and price
# then: piece, shipping, customs, known, complete, and what is left
SUMS = [
    ((500, "USD"), 500, numbers(KILO, 10), {}, "USD", 2000, 500, 400, 90, 990, True, 1010),
    ((3500, "CNY"), 500, numbers(KILO, 10), {}, "USD", 2000, 500, 400, 90, 990, True, 1010),
    # 142.857 becomes 143, and 19.15 becomes 20.
    ((1000, "CNY"), 300, numbers(KILO, 5), {}, "USD", 1000, 143, 240, 20, 403, True, 597),
    ((200, "USD"), None, numbers(FREE, 0, 1600), {}, "USD", 1160, 200, 0, 0, 200, True, 800),
    # Without 16% tax, 862.07 is left of 1000.
    ((200, "USD"), None, numbers(FREE, 0, 1600), {}, "USD", 1000, 200, 0, 0, 200, True, 662),
    ((100, "USD"), 250, numbers((1000, "USD"), 25), {}, "KES", 100_000,
     13_000, 32_500, 11_375, 56_875, True, 43_125),
    ((900, "USD"), None, numbers(None, 0), {"shipping_minor": 200, "shipping_currency": "USD"},
     "USD", 1000, 900, 200, 0, 1100, True, -100),
    ((500, "USD"), 500, numbers(KILO, 10), {"customs": 0}, "USD", 2000,
     500, 400, 0, 900, True, 1100),
    ((500, "USD"), 500, numbers(KILO, 10), {"other_minor": 75}, "USD", 2000,
     500, 400, 90, 1065, True, 935),
    ((500, "USD"), 500, numbers(KILO, 10), {"weight_grams": 1000}, "USD", 2000,
     500, 800, 130, 1430, True, 570),
    ((500, "USD"), 500, numbers(KILO, 10), {"shipping_minor": 160, "shipping_currency": "EUR"},
     "USD", 2000, 500, 200, 70, 770, True, 1230),
    ((500, "USD"), 500, numbers(KILO, 10), {"own_minor": 300, "own_currency": "USD"},
     "USD", 2000, 300, 400, 70, 770, True, 1230),
    # Every part that has begun counts whole.
    ((1, "USD"), 1, numbers((1, "USD"), 1), {}, "USD", 3, 1, 1, 1, 3, True, 0),
    # Not known is not zero.
    ((500, "USD"), None, numbers(KILO, 10), {}, "USD", 2000, 500, None, None, 500, False, 1500),
    ((500, "USD"), 500, numbers(KILO), {}, "USD", 2000, 500, 400, None, 900, False, 1100),
    ((500, "USD"), None, numbers(FREE, 10), {}, "USD", 2000, 500, 0, 50, 550, True, 1450),
    ((500, "USD"), 500, numbers(KILO, 200), {}, "USD", 2000, 500, 400, 1800, 2700, True, -700),
    ((500, "USD"), 500, numbers(None, 0), {}, "USD", 2000, 500, None, 0, 500, False, 1500),
    ((500, "USD"), 500, numbers((5600, "CNY"), 3, 2000), {}, "EUR", 1500,
     400, 320, 22, 742, True, 508),
    (None, 500, numbers(KILO, 10), {}, "USD", 300, None, 400, None, 400, False, -100),
]  # fmt: skip


@pytest.mark.parametrize("case", SUMS)
def test_sums_by_hand(case: Any) -> None:
    piece, grams, store, own, currency, price, *want, left = case
    product = {"currency": currency}
    source = {"cost_minor": piece[0], "cost_currency": piece[1]} if piece else {}
    if grams:
        source["weight_grams"] = grams
    if piece is None:  # the owner typed it, and has said only what it weighs
        source, own = {}, {"weight_grams": grams}
    found = worst(product, source, own, store, {None: price})
    costs = found.costs
    assert [costs.piece, costs.shipping, costs.customs, costs.known, costs.complete] == want
    assert found.left == left


def test_there_are_twenty() -> None:
    assert len(SUMS) == 20


def test_the_owner_knows_the_weight_better() -> None:
    store = numbers(KILO)
    assert cost_of(store, "USD", None, 500).weight_from == "marketplace"
    both = cost_of(store, "USD", None, 500, {"weight_grams": 700})
    assert (both.weight_from, both.weight_grams) == ("owner", 700)
    assert cost_of(store, "USD", None).weight_from is None


def test_the_day_of_the_rate_is_there_when_one_was_used() -> None:
    assert cost_of(numbers(), "USD", (500, "USD")).rate_day is None
    foreign = cost_of(numbers(), "USD", (500, "CNY"))
    assert (foreign.rate, foreign.rate_day) == ("0.142857", "2026-12-29")
    shipped = cost_of(numbers((500, "EUR")), "USD", (500, "USD"), 100)
    assert (shipped.rate, shipped.rate_day) == (None, "2026-12-29")


def test_a_currency_without_a_rate_is_not_known() -> None:
    assert cost_of(numbers(FREE, 0), "USD", (500, "XXX")).piece is None


def test_products_without_tax() -> None:
    prices = {None: 1160}
    taxed = worst({"currency": "USD"}, None, None, numbers(tax=1600), prices)
    free = worst({"currency": "USD", "tax_free": True}, None, None, numbers(tax=1600), prices)
    assert (taxed.net, free.net) == (1000, 1160)


def test_the_version_that_earns_least() -> None:
    small, large, new = uuid4(), uuid4(), uuid4()
    product: Any = {
        "currency": "USD",
        "variants": [
            {"id": small, "choices": {"Size": "S"}},
            {"id": large, "choices": {"Size": "L"}},
        ],
    }
    source = {
        "cost_minor": 400,
        "cost_currency": "USD",
        "variant_costs": [
            {"choices": {"Size": "S"}, "cost_minor": 400},
            {"choices": {"Size": "L"}, "cost_minor": 700},
        ],
    }
    store = numbers(FREE, 0)
    found = worst(product, source, None, store, {small: 1000, large: 1100})
    assert (found.costs.piece, found.left) == (700, 400)
    # The cheap one can be the worst, if its price is low.
    assert worst(product, source, None, store, {small: 500, large: 1100}).left == 100
    # Nobody knows any more which version this was, so the dearest counts.
    product["variants"] = [{"id": new, "choices": {"Size": "Huge"}}]
    assert worst(product, source, None, store, {new: 1000}).costs.piece == 700


def test_a_price_that_covers_everything() -> None:
    piece = (500, "USD")

    def price(store: Numbers, grams: int | None = 500, **more: Any) -> int | None:
        costs = cost_of(store, "USD", piece, grams)
        return suggested(store, "USD", piece, costs, **more)

    # 9.90 is 60 percent of 16.50. With 16% tax, that is 19.14.
    assert price(numbers(KILO, 10, margin=40)) == 1650
    assert price(numbers(KILO, 10, 1600, margin=40)) == 1914
    assert price(numbers(KILO, 10, 1600, margin=40), tax_free=True) == 1650
    assert price(numbers(KILO, 10, margin=40), lowest=2500) == 2500
    # Without a margin it is as always, but never below the cost with its tax.
    assert price(numbers()) == suggest_price(500, "USD", "USD") == 1500
    assert price(numbers(KILO, 200)) == 2700
    assert price(numbers(KILO, 200, 1600)) == 3132
    # While a part is not known, a small margin does not make it cheaper than today.
    assert price(numbers(None, 10, margin=10)) == 1500


@pytest.mark.parametrize("tax", [0, 500, 1600, 1950])
@pytest.mark.parametrize("margin", [1, 33, 90])
def test_the_margin_is_really_left(tax: int, margin: int) -> None:
    store = numbers(KILO, 7, tax, margin=margin)
    for cost in range(1, 400, 7):
        costs = cost_of(store, "USD", (cost, "USD"), 333)
        price = suggested(store, "USD", (cost, "USD"), costs)
        assert price is not None
        net = without_tax(price, tax)
        assert (net - costs.known) * 100 >= net * margin


def test_tax_goes_there_and_back() -> None:
    for net in range(1, 500):
        for rate in (0, 500, 1600, 1950):
            price = with_tax(net, rate)
            assert without_tax(price, rate) >= net > without_tax(price - 1, rate)


def test_the_first_order() -> None:
    assert first_order(numbers(), "USD", (480, "USD"), 100) == 48_000
    assert first_order(numbers(), "USD", (1000, "CNY"), 100) == 14_286  # and not 143 x 100
    assert first_order(numbers(), "USD", None, 100) is None


def test_codes() -> None:
    percent = {"kind": "percent", "value": 25, "smallest_minor": 5000}
    assert after_code(1000, percent) == (750, 1)
    off = {"kind": "sum", "value": 300, "smallest_minor": 0}
    assert after_code(1000, off) == (700, 1)
    assert after_code(200, off) == (0, 1)
    # Whoever has to buy for 25.00 takes three of them.
    assert after_code(1000, {**off, "smallest_minor": 2500}) == (2700, 3)
