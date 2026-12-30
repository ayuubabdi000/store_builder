"""What one piece really costs the owner, and a price that covers it (011, FR-1007 to FR-1012).

It only calculates, in whole cents of the store's currency, and never with AI. Each cost is rounded
up, and what is left for the owner is rounded down. **What nobody knows is None, and never zero.**
The rules are explained in specs/011-better-sourcing/research.md, R8.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_CEILING, Decimal
from math import ceil
from typing import Any, Literal
from uuid import UUID

from store_builder.commerce.sums import WHOLE, code_takes, lower
from store_builder.marketplace.catalog import FIRST_RATES, Rates, suggest_price

Record = Mapping[str, Any]
Amount = tuple[int, str]  # whole cents, and their currency
NOTHING: Record = {}


@dataclass(frozen=True)
class Numbers:
    """What counts for a whole store: the owner's own numbers, its tax, and today's rates."""

    rates: Rates = field(default=FIRST_RATES)
    tax: int = 0  # in hundredths of a percent
    margin: int | None = None  # percent of the price without tax
    kilo: Amount | None = None  # what shipping costs for one kilo
    customs: int | None = None  # percent


@dataclass(frozen=True)
class Costs:
    """Of one piece, in the store's currency."""

    piece: int | None
    shipping: int | None
    customs: int | None
    other: int  # only the owner can name any, so nothing named means none
    weight_grams: int | None
    weight_from: Literal["marketplace", "owner"] | None
    rate: str | None  # from the supplier's currency
    rate_day: str | None  # if any part was in another currency

    @property
    def known(self) -> int:
        return (self.piece or 0) + (self.shipping or 0) + (self.customs or 0) + self.other

    @property
    def complete(self) -> bool:
        return None not in (self.piece, self.shipping, self.customs)


@dataclass(frozen=True)
class Left:
    """What is left of a price. Below zero, the owner loses money."""

    costs: Costs
    amount: Amount | None  # what the supplier or the owner said that one piece costs
    price: int  # what a shopper pays
    net: int  # without its tax

    @property
    def left(self) -> int:
        return self.net - self.costs.known


def _up(amount: Decimal) -> int:
    return int(amount.to_integral_value(ROUND_CEILING))


def _amount(record: Record, name: str) -> Amount | None:
    minor = record.get(f"{name}_minor")
    return None if minor is None else (minor, record[f"{name}_currency"])


def without_tax(price: int, rate: int) -> int:
    return price * WHOLE // (WHOLE + rate)


def with_tax(net: int, rate: int) -> int:
    """The smallest price that leaves so much."""
    return -(-net * (WHOLE + rate) // WHOLE)


def cost_of(
    numbers: Numbers,
    currency: str,
    piece: Amount | None,
    weight: int | None = None,
    own: Record = NOTHING,
) -> Costs:
    """`own` is what the owner said about this product. It comes before everything else."""
    used: set[str] = set()

    def here(amount: Amount | None, times: Decimal = Decimal(1)) -> int | None:
        if amount is None:
            return None
        exact = numbers.rates.exact(amount[0], amount[1], currency)
        if exact is None:
            return None
        if amount[1] != currency:
            used.add(amount[1])
        return _up(exact * times)

    grams = own.get("weight_grams") or weight
    paid = here(piece)
    shipping = here(_amount(own, "shipping"))
    if shipping is None and numbers.kilo and numbers.kilo[0] == 0:
        shipping = 0  # free, so the weight does not matter
    elif shipping is None and grams:
        shipping = here(numbers.kilo, Decimal(grams) / 1000)
    percent = own.get("customs", numbers.customs)
    if percent == 0:
        customs: int | None = 0
    elif percent is None or paid is None or shipping is None:
        customs = None
    else:
        customs = -(-(paid + shipping) * percent // 100)
    return Costs(
        piece=paid,
        shipping=shipping,
        customs=customs,
        other=own.get("other_minor", 0),
        weight_grams=grams,
        weight_from=("owner" if own.get("weight_grams") else "marketplace") if grams else None,
        rate=numbers.rates.text(piece[1], currency) if piece and piece[1] != currency else None,
        rate_day=numbers.rates.day if used else None,
    )


def suggested(
    numbers: Numbers,
    currency: str,
    piece: Amount,
    costs: Costs,
    *,
    tax_free: bool = False,
    lowest: int = 1,
) -> int | None:
    """Covers all known costs, and leaves the owner's margin. Without a margin, or while a part is
    not known, it is never less than three times the supplier's price, as it always was."""
    usual = suggest_price(*piece, currency, lowest, numbers.rates)
    if usual is None:
        return None
    tax = 0 if tax_free else numbers.tax
    if numbers.margin is None:
        return max(usual, with_tax(costs.known, tax))
    net = -(-costs.known * 100 // (100 - numbers.margin))
    price = max(with_tax(net, tax), lowest, 1)
    return price if costs.complete else max(price, usual)


# Prices of a product


def least_asked(price: int, lowered: Record | None, now: datetime) -> int:
    """The lowest that a shopper will pay, also through a discount that begins later."""
    return lower(price, lowered) if lowered and lowered["ends"] > now else price


def _paid(source: Record, own: Record, choices: Record | None) -> Amount | None:
    """What one piece of this version costs. The owner's own number comes first."""
    if said := _amount(own, "own"):
        return said
    if not source:
        return None
    now = source.get("now_minor", source["cost_minor"])  # from the last look, if there was one
    known: list[Record] = []
    if choices is not None:
        known = [*source.get("now_variant_costs", []), *source.get("variant_costs", [])]
    if known:
        same = (one["cost_minor"] for one in known if one["choices"] == choices)
        # If the owner has renamed it, nobody knows which one it was. Then the dearest counts.
        dearest = max(now, *(one["cost_minor"] for one in known))
        return next(same, dearest), source["cost_currency"]
    return now, source["cost_currency"]


def worst(
    product: Record,
    source: Record | None,
    own: Record | None,
    numbers: Numbers,
    prices: Mapping[UUID | None, int],
) -> Left:
    """The version on which the owner earns least. `prices` are what shoppers pay for each one."""
    source, own = source or NOTHING, own or NOTHING
    versions: Iterable[Record] = product.get("variants") or [{"id": None, "choices": None}]
    tax = 0 if product.get("tax_free") else numbers.tax
    found = []
    for one in versions:
        amount = _paid(source, own, one["choices"])
        costs = cost_of(numbers, product["currency"], amount, source.get("weight_grams"), own)
        price = prices[one["id"]]
        found.append(Left(costs, amount, price, without_tax(price, tax)))
    return min(found, key=lambda one: one.left)


def first_order(numbers: Numbers, currency: str, piece: Amount | None, count: int) -> int | None:
    """What the supplier wants for the smallest order, without shipping."""
    exact = numbers.rates.exact(piece[0] * count, piece[1], currency) if piece else None
    return None if exact is None else _up(exact)


# Codes


def after_code(price: int, code: Record) -> tuple[int, int]:
    """What is left to pay for the smallest order that a code counts for, and how many pieces that
    is. Only for a sum off the whole order does the number of pieces matter."""
    pieces = 1
    if code["kind"] == "sum":
        pieces = max(1, ceil(code["smallest_minor"] / price))
    goods = price * pieces
    return goods - code_takes(goods, code), pieces
