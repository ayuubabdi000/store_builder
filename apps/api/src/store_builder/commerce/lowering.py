"""Lowered prices, and the honest price beside them (006, FR-509).

The price beside a lowered one is the lowest that was asked in the 30 days before it began. So
nobody can raise a price for a day and then "lower" it.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from store_builder.commerce.sums import is_lowered, lower, price_now
from store_builder.core.database import Record

LOOKS_BACK = timedelta(days=30)
REMEMBERED = 50  # changes of one product
Prices = dict[UUID | None, int]


@dataclass(frozen=True)
class Asked:
    now: int
    usual: int | None  # only if it is higher


def own_prices(product: Mapping[str, Any]) -> Prices:
    """Without any lowering. A version is named by its ID, and a product without them by None."""
    variants = product.get("variants", [])
    return {None: product["price_minor"], **{one["id"]: one["price_minor"] for one in variants}}


def lowest(product: Mapping[str, Any]) -> int:
    """Of what can be bought. With versions, nobody pays the product's own price."""
    variants = product.get("variants", [])
    return int(min((one["price_minor"] for one in variants), default=product["price_minor"]))


def asked(product: Mapping[str, Any], now: datetime | None = None) -> dict[UUID | None, Asked]:
    """What each version costs at this moment."""
    now = now or datetime.now(UTC)
    own, lowered = own_prices(product), product.get("lowered")
    if not lowered or not is_lowered(lowered, now):
        return {key: Asked(price, None) for key, price in own.items()}
    since = lowered["begins"] - LOOKS_BACK
    before = [one for one in product.get("prices", []) if one["until"] > since]
    found = {}
    for key, price in own.items():
        earlier = [
            old["price_minor"] for one in before for old in one["prices"]
            if old["variant_id"] == key
        ]  # fmt: skip
        usual, less = min([price, *earlier]), lower(price, lowered)
        found[key] = Asked(less, usual if usual > less else None)
    return found


def remember(product: Mapping[str, Any], now: datetime) -> list[Record]:
    """What was asked until this moment, before the price or its lowering changes."""
    own, lowered = own_prices(product), product.get("lowered")

    def entry(prices: Prices, until: datetime) -> Record:
        kept = [{"variant_id": key, "price_minor": price} for key, price in prices.items()]
        return {"until": until, "prices": kept}

    entries = [entry(own, now)]
    if lowered and lowered["begins"] < now:
        moment = lowered["begins"]
        less = {key: price_now(price, lowered, moment) for key, price in own.items()}
        entries.insert(0, entry(less, min(now, lowered["ends"])))
    return entries


def pushed(product: Mapping[str, Any], now: datetime) -> Record:
    """For `$push`: the newest ones stay."""
    return {"prices": {"$each": remember(product, now), "$slice": -REMEMBERED}}
