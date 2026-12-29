"""What AI work costs, compared with a calculation by hand (008, FR-701, FR-713, NFR-701)."""

import random
from datetime import UTC, datetime
from fractions import Fraction
from uuid import uuid4

import pytest

from store_builder.credits.costs import cost_of, entry_of
from store_builder.credits.prices import EACH_PICTURE, FIRST, FREE, price_of
from store_builder.jobs.registry import KINDS
from store_builder.jobs.services import MOST_TEXT

ONE_DOLLAR = {"input": 1_000_000, "output": 1_000_000, "search": 1_000, "picture": 1_100}
APART = {"input": 150_000, "output": 600_000, "search": 0, "picture": 0}
# input, output, searches, pictures, provider, millionths of a dollar
BY_HAND = [
    (15_585, 0, 0, 0, ONE_DOLLAR, 15_585),
    (30_000, 6_000, 0, 0, ONE_DOLLAR, 36_000),
    (15_585, 0, 30, 0, ONE_DOLLAR, 45_585),
    (0, 0, 0, 1, ONE_DOLLAR, 1_100),
    (0, 0, 0, 3, ONE_DOLLAR, 3_300),
    (1_000_000, 1_000_000, 0, 0, APART, 750_000),
    (30_000, 6_000, 30, 2, APART, 8_100),
    (3, 0, 0, 0, APART, 0),  # 0.45 of a millionth
    (10, 0, 0, 0, APART, 2),  # 1.5, and a half goes up
    (3, 1, 0, 0, APART, 1),  # 0.45 and 0.6 together, so rounded only once
    (0, 0, 0, 0, ONE_DOLLAR, 0),
]


def use(*numbers: int) -> dict[str, int]:
    return dict(zip(("input", "output", "searches", "pictures"), numbers, strict=True))


@pytest.mark.parametrize("one", BY_HAND)
def test_costs_by_hand(one: tuple) -> None:
    assert cost_of(use(*one[:4]), one[4]) == one[5]


def test_a_hundred_with_exact_fractions() -> None:
    chance = random.Random(8)  # noqa: S311
    for _ in range(100):
        used = use(*(chance.randrange(most) for most in (250_000, 60_000, 31, 6)))
        price = {name: chance.randrange(5_000_000) for name in ONE_DOLLAR}
        exact = (
            Fraction(used["input"] * price["input"] + used["output"] * price["output"], 1_000_000)
            + used["searches"] * price["search"]
            + used["pictures"] * price["picture"]
        )
        found = cost_of(used, price)
        assert isinstance(found, int) and abs(found - exact) <= Fraction(1, 2)


def test_every_kind_of_work_has_a_price_or_is_free() -> None:
    assert set(KINDS) == set(FIRST) | FREE
    assert not set(FIRST) & FREE and set(FIRST) >= EACH_PICTURE
    assert all(isinstance(price, int) and 0 < price <= 1_000 for price in FIRST.values())
    assert set(MOST_TEXT) <= set(KINDS)


def test_prices() -> None:
    assert price_of("edit_store") == 12 and price_of("create_store") == 15
    assert price_of("create_missing_images", 4) == 4
    assert price_of("create_store", 4) == 15
    assert price_of("build_store") == 12 and price_of("build_store", 9) == 21
    assert price_of("publish_store") == 0
    with pytest.raises(KeyError):
        price_of("something_new")


@pytest.mark.parametrize(
    ("kind", "status", "used", "reserved", "credits"),
    [
        ("edit_store", "succeeded", {"calls": 2}, {"pictures": 0}, 12),
        ("create_missing_images", "succeeded", {"images": 5}, {"pictures": 4}, 4),
        ("edit_store", "failed", {"calls": 2}, {"pictures": 0}, 0),
        ("edit_store", "cancelled", {"calls": 1}, {"pictures": 0}, 12),
        ("create_image", "cancelled", {"images": 1}, {"pictures": 1}, 1),
        ("search_products", "cancelled", {"searches": 1}, {"pictures": 0}, 10),
        ("edit_store", "cancelled", {}, {"pictures": 0}, 0),
        ("edit_store", "succeeded", {"calls": 2}, None, 0),  # the operator's own work
        ("publish_store", "succeeded", {}, {"pictures": 0}, 0),
        ("not_known", "succeeded", {}, {"pictures": 0}, 0),
    ],
)
def test_what_it_brings_in(kind: str, status: str, used: dict, reserved: dict | None,
                           credits: int) -> None:  # fmt: skip
    job = {"_id": uuid4(), "kind": kind, "status": status, "usage": used, "store_id": uuid4()}
    if reserved is not None:
        job["reserved"] = {**reserved, "account_id": uuid4()}
    entry = entry_of(job, datetime(2027, 1, 31, 23, 59, tzinfo=UTC))
    assert entry["credits"] == credits and entry["month"] == "2027-01"
    # Neither the store nor the account may ever be in it.
    assert set(entry) == {
        "_id", "month", "kind", "ended", "credits", "input", "output", "searches", "pictures",
        "agents",
    }  # fmt: skip


def test_each_agent_is_written_down_without_the_job() -> None:
    numbers = {"answers": 2, "again": 1, "input": 50, "output": 20, "tenths": 31}
    job = {"_id": uuid4(), "kind": "create_brand", "status": "succeeded",
           "usage": {"calls": 2, "agents": {"product": numbers, "brand": numbers}}}  # fmt: skip
    entry = entry_of(job, datetime(2027, 1, 5, tzinfo=UTC))
    assert entry["agents"] == [{"agent": name, **numbers} for name in ("brand", "product")]
