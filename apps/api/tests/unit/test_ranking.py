"""Good suppliers come first, by fixed rules (011, FR-1002, FR-1003, FR-1005)."""

import random
from typing import Any

import pytest

from store_builder.marketplace.base import Candidate, Facts
from store_builder.sourcing.ranking import (
    fair_score,
    fit_at,
    points,
    ranked,
    reason_for,
    supplier_points,
)

STRONG = Facts(verified=True, ready_to_ship=True, years=9, score=480, count=600, response=99)
WEAK = Facts(verified=False, ready_to_ship=False, years=0, score=310, count=80, response=55)


def item(name: str, facts: Facts | None = None, fit: int = 80, **more: Any) -> Candidate:
    given = {"price_minor": 500, "currency": "USD", **more}
    about = {"marketplace": "alibaba", "listing_id": name, "title": name}
    return Candidate.model_validate({**about, "facts": facts or Facts(), "fit": fit, **given})


def names(found: list[Candidate]) -> list[str]:
    return [one.listing_id for one in found]


def test_a_good_supplier_beats_a_slightly_cheaper_one() -> None:
    better, cheaper = item("good", STRONG, 78, price_minor=520), item("cheap", WEAK, 80)
    assert names(ranked([cheaper, better, item("unknown")])) == ["good", "unknown", "cheap"]


def test_what_does_not_fit_stays_behind() -> None:
    """The best supplier of something else is no help."""
    assert names(ranked([item("other", STRONG, 5), item("right", WEAK, 100)])) == ["right", "other"]


def test_the_same_order_every_time() -> None:
    found = [item(f"n{n}", [STRONG, WEAK, Facts()][n % 3], 80 - n % 4) for n in range(40)]
    first = names(ranked(found))
    for seed in range(20):
        random.Random(seed).shuffle(found)  # noqa: S311
        assert names(ranked(found)) == first


def test_equal_points_go_by_price_and_then_by_name() -> None:
    yuan = item("yuan", price_minor=700, currency="CNY")  # about 1.04 dollars
    found = [item("b"), item("a"), yuan, item("c", price_minor=300)]
    assert names(ranked(found)) == ["yuan", "c", "a", "b"]


def test_few_reviews_count_less() -> None:
    one, many = Facts(score=500, count=1), Facts(score=470, count=300)
    assert round(fair_score(one) or 0) == 433 and round(fair_score(many) or 0) == 467
    assert supplier_points(many) > supplier_points(one)


@pytest.mark.parametrize("facts", [Facts(), Facts(score=500, count=0), Facts(delivery="soon")])
def test_an_unknown_supplier_is_in_the_middle(facts: Facts) -> None:
    assert supplier_points(facts) == 20
    assert supplier_points(WEAK) < 20 < supplier_points(STRONG) <= 40


def test_points_stay_between_0_and_100() -> None:
    best = Facts(verified=True, ready_to_ship=True, years=100, score=500, count=10**9, response=100)
    worst = Facts(verified=False, ready_to_ship=False, years=0, score=0, count=10**9, response=0)
    assert round(points(item("x", best, 100))) == 100 and points(item("x", worst, 0)) == 0


def test_a_paid_place_gives_no_advantage() -> None:
    assert [fit_at(n) for n in (0, 1, 47, 50, 90)] == [100, 98, 6, 0, 0]
    assert fit_at(0, paid=True) == fit_at(40, paid=True) == 50


def test_the_reason_says_only_what_is_known() -> None:
    assert reason_for(item("x", STRONG)) == (
        "It fits the search well, and its supplier is verified by the marketplace, has been there "
        "for 9 years, has 4.8 of 5 from 600 reviews, answers 99% of all questions, and can send it "
        "at once."
    )
    assert reason_for(item("x", Facts(years=1), 40)) == (
        "It fits the search, and its supplier has been there for 1 year."
    )
    nothing = "It fits the search well. The marketplace says nothing about its supplier."
    assert reason_for(item("x")) == nothing
    # A weak one is not praised, and what speaks against it is beside it on the page.
    assert "verified" not in reason_for(item("x", WEAK))
    assert len(reason_for(item("x", STRONG))) <= 300


def test_facts_of_two_answers() -> None:
    """The newer one counts, and stars never get the number of others."""
    details = Facts(verified=False, score=460, count=12)
    both = details.or_else(Facts(verified=True, years=4, score=500, count=900, response=97))
    assert both == Facts(verified=False, years=4, score=460, count=12, response=97)
