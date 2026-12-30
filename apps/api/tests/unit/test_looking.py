"""What a look at a supplier's price finds (011, FR-1015 to FR-1017). Without a database."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest

from store_builder.marketplace.base import Listing
from store_builder.marketplace.catalog import Rates
from store_builder.sourcing.costs import Numbers
from store_builder.sourcing.looking import NEVER, after_answer, after_gone, same_product, seen

NOW = datetime(2026, 12, 30, tzinfo=UTC)
DAY = timedelta(days=1)


def rates(day: str = "2026-12-29", **units: int) -> Rates:
    return Rates(day, {"USD": Decimal(1), "KES": Decimal(units.get("KES", 100))})


def look(now_minor: Any = 500, *, lost: bool = False, **more: Any) -> Any:
    """A product for 10.00 that costs 5.00. Shipping and customs are free."""
    price, currency = more.pop("price", 1000), more.pop("currency", "USD")
    today = more.pop("today", rates())
    before = more.pop("before", rates("2026-12-22"))
    title = more.pop("title", "Beeswax pillar candle")
    versions = more.pop("versions", {})
    product = {
        "currency": currency,
        "price_minor": price,
        "variants": [
            {"id": uuid4(), "choices": {"Size": size}, "price_minor": price} for size in versions
        ],
    }
    source = {
        "cost_minor": 500,
        "cost_currency": "USD",
        "title": "Beeswax pillar candle",
        **({"variant_costs": [{"choices": {"Size": s}, "cost_minor": 500} for s in versions]}
           if versions else {}),
        **more.pop("source", {}),
    }  # fmt: skip
    listing = Listing.model_validate(
        {
            "marketplace": "alibaba", "listing_id": "1", "title": title, "currency": "USD",
            "price_minor": now_minor,
            "options": [{"name": "size", "values": list(versions)}] if versions else [],
            "variants": [{"choices": [s], "price_minor": p} for s, p in versions.items()],
            **more,
        }
    )  # fmt: skip
    numbers = Numbers(today, kilo=(0, "USD"), customs=0)
    return after_answer(
        product, source, None, listing, numbers, replace(numbers, rates=before), NOW,
        lost_already=lost,
    )  # fmt: skip


@pytest.mark.parametrize(("price", "told"), [(300, False), (500, False), (524, False), (525, True)])
def test_dearer_from_five_percent(price: int, told: bool) -> None:
    found = look(price)
    want = {"before_minor": 500, "after_minor": price, "currency": "USD"}
    assert found.changes == ({"dearer": want} if told else {})
    assert found.source["$set"]["now_minor"] == price
    assert found.source["$set"]["look_at"] == NOW + 7 * DAY


def test_many_small_steps_are_one_large_one() -> None:
    """It is compared with what the owner knows, and not with the week before."""
    assert "dearer" in look(530, source={"now_minor": 520}).changes


def test_the_version_that_rose_most() -> None:
    found = look(500, versions={"S": 500, "L": 700})
    assert found.changes["dearer"]["after_minor"] == 700
    assert len(found.source["$set"]["now_variant_costs"]) == 2


def test_a_loss_through_the_supplier() -> None:
    assert look(1001).changes["loss"] == {"because": "supplier"}
    assert "loss" not in look(1000).changes
    # They have chosen to sell it with a loss. That is no news.
    assert "loss" not in look(500, price=400).changes
    assert "loss" in look(500, price=400, lost=True).changes


def test_a_loss_through_the_money() -> None:
    """5.00 dollars were 500 shillings and are 600 now, for a product of 550."""
    shillings: Any = {"currency": "KES", "price": 55_000}
    assert look(500, **shillings).changes == {}
    fell = look(500, today=rates(KES=120), **shillings)
    assert fell.changes == {"loss": {"because": "money"}}
    # An old rate proves nothing.
    old = look(500, today=rates("2026-12-20", KES=120), **shillings)
    assert old.changes == {}


def test_gone_needs_two_days() -> None:
    first = after_gone({}, NOW)
    assert first.changes is None and first.source["$set"]["look_at"] == NOW + DAY
    since = {"gone_since": NOW}
    soon = after_gone(since, NOW + timedelta(hours=2))
    assert soon.changes is None and soon.source["$set"]["look_at"] == NOW + DAY
    second = after_gone(since, NOW + DAY)
    assert second.changes == {"gone": {}} and second.source["$set"]["look_at"] == NEVER
    assert "gone_since" in look().source["$unset"]  # it is there again


def test_another_product_is_not_compared() -> None:
    found = look(9_000, title="Plastic garden chair")
    assert found.changes == {"changed": {}} and "now_minor" not in found.source["$set"]


@pytest.mark.parametrize(
    ("before", "now", "same"),
    [
        ("Beeswax pillar candle", "Candle beeswax PILLAR, 2027 new style", True),
        ("Beeswax pillar candle", "Garden chair", False),
        ("Beeswax pillar candle natural gift", "Candle for homes", False),
        ("纯棉短袖T恤男士夏季", "男士夏季纯棉短袖T恤 新款", True),
        ("纯棉短袖T恤男士夏季", "塑料花园椅子户外", False),
        ("", "Anything", True),
    ],
)
def test_the_same_product(before: str, now: str, same: bool) -> None:
    assert same_product(before, now) is same


def test_an_unreadable_price_says_nothing() -> None:
    for found in (look(None), look(9_000, currency="CNY")):
        if found.changes is not None:
            continue
        assert "now_minor" not in found.source["$set"]
    assert look(None).changes is None


def test_what_seen_takes_over() -> None:
    source = {
        "cost_minor": 500,
        "now_minor": 600,
        "variant_costs": [{"choices": {"Size": s}, "cost_minor": 500} for s in "SL"],
        "now_variant_costs": [{"choices": {"Size": "S"}, "cost_minor": 650}],
    }
    for what in ("dearer", "loss"):
        update: Any = seen({"what": what}, source, NOW)
        assert update["$set"]["cost_minor"] == 600
        assert [one["cost_minor"] for one in update["$set"]["variant_costs"]] == [650, 500]
    assert seen({"what": "gone"}, source, NOW) is None
    changed: Any = seen({"what": "changed"}, source, NOW)
    assert changed["$unset"] == {"title": ""} and "cost_minor" not in changed["$set"]


def test_an_old_delivery_date_goes_away() -> None:
    facts = {"years": 3, "response": 90, "delivery": "Delivery by Jan 08", "at": NOW - 7 * DAY}
    kept = look(source={"facts": facts}).source["$set"]["facts"]
    assert kept == {"years": 3, "response": 90, "at": NOW}
