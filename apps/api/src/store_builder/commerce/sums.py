"""The one place that calculates sums: prices, discounts, delivery, and tax (006, FR-511).

Cart, order, and receipt all ask here, so that they always agree. Everything is a whole number of
the currency's smallest unit. Nothing here reads or saves anything.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

WHOLE = 10_000  # 100 percent, in hundredths of a percent


def _half_up(above: int, below: int) -> int:
    return (2 * above + below) // (2 * below)


def part_of(amount: int, percent: int) -> int:
    """So many whole percent of an amount, half up."""
    return _half_up(amount * percent, 100)


def tax_inside(amount: int, rate: int) -> int:
    """The tax that a sum has in it already. `rate` is in hundredths of a percent."""
    return _half_up(amount * rate, WHOLE + rate)


def is_lowered(lowered: Mapping[str, Any] | None, now: datetime) -> bool:
    return bool(lowered) and lowered["begins"] <= now < lowered["ends"]  # type: ignore[index]


def lower(price: int, lowered: Mapping[str, Any]) -> int:
    """Never below the smallest unit, and never above the price."""
    if lowered["kind"] == "percent":
        less = part_of(price, lowered["value"])
    else:
        less = lowered["value"]
    return max(min(price, 1), price - less)


def price_now(price: int, lowered: Mapping[str, Any] | None, now: datetime) -> int:
    return lower(price, lowered) if lowered and is_lowered(lowered, now) else price


def share(amount: int, weights: Sequence[int]) -> list[int]:
    """Splits an amount fairly. The parts together are exactly the amount."""
    whole = sum(weights)
    if whole == 0:
        return [0] * len(weights)
    parts = [amount * one // whole for one in weights]
    # What is left goes to those who lost most by rounding, the first ones before the others.
    order = sorted(range(len(weights)), key=lambda at: (-(amount * weights[at] % whole), at))
    for at in order[: amount - sum(parts)]:
        parts[at] += 1
    return parts


def code_takes(goods: int, code: Mapping[str, Any]) -> int:
    """What a code takes off the products. Never more than they cost."""
    less = part_of(goods, code["value"]) if code["kind"] == "percent" else code["value"]
    return min(goods, less)


@dataclass(frozen=True)
class Item:
    unit: int  # what one costs now
    quantity: int
    tax_free: bool = False


@dataclass(frozen=True)
class Taxed:
    rate: int
    amount: int  # with the tax
    tax: int


@dataclass(frozen=True)
class Sums:
    goods: int  # before the discount
    discount: int
    delivery: int
    total: int  # what the shopper pays
    shares: list[int]  # what the discount takes off each line


def add_up(items: Sequence[Item], code: Mapping[str, Any] | None = None, delivery: int = 0) -> Sums:
    """The delivery is never cheaper through a code."""
    lines = [one.unit * one.quantity for one in items]
    goods = sum(lines)
    discount = code_takes(goods, code) if code else 0
    return Sums(goods, discount, delivery, goods - discount + delivery, share(discount, lines))


def taxes(items: Sequence[Item], sums: Sums, rate: int) -> list[Taxed]:
    """One entry for each rate that occurs, the store's own first. Without a rate, none at all."""
    if rate == 0:
        return []
    amounts = {rate: sums.delivery, 0: 0}
    for one, less in zip(items, sums.shares, strict=True):
        amounts[0 if one.tax_free else rate] += one.unit * one.quantity - less
    return [Taxed(r, a, tax_inside(a, r)) for r, a in amounts.items() if a]
