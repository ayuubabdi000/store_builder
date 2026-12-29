"""The right to spend money on a server (010, FR-910, FR-911, FR-913, FR-929, BD-INF-001).

That a server is needed says nothing here. This only decides. OrderData in core/database.py asks
it, reserves the money, and writes the order down, all or nothing.
"""

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from typing import Any, Literal

from store_builder.hosting.base import Offer
from store_builder.hosting.capacity import places_of
from store_builder.hosting.limits import missing

MONTHS = 3  # so long a server is paid for before it is bought
# What only the operator can allow, with the sentence that they read.
IN_THE_WAY = {
    "price_above": "It costs more than your limit for one server.",
    "month_above": "With it, this month would cost more than your limit.",
    "not_allowed": "Its size, place, or system is not on your list.",
    "size_unknown": "The provider does not say how much memory it has.",
    "own_money": "Customers have not paid enough, so money that you added by hand is needed.",
}
# What nobody can allow.
Refusal = Literal[
    "undecided",  # one of the operator's decisions is missing
    "off",
    "book_wrong",  # the sums do not fit the newest entry
    "no_places",  # the server is too small for a single store
    "another_order",
    "not_covered",  # the money is not there
    "not_waiting",
    "changed",  # another amount than the one that was read
]


@dataclass(frozen=True)
class Wanted:
    """The names are those of the operator's list."""

    item_id: str
    data_center_id: int
    template_id: int


@dataclass(frozen=True)
class Began:
    result: Literal["reserved", "waits", "refused"]
    why: tuple[str, ...] = ()
    order: dict[str, Any] | None = None


def with_tax(amount: int, tax: int) -> int:
    """Rounded up to a cent, so that it is never too little."""
    return -(-amount * (100 + tax) // 100)


def _first(offer: Offer) -> int:
    """The first period is often cheaper, and that never counts. If it is dearer, it does."""
    return max(offer.price, offer.first_price)


def bill_of(offer: Offer, tax: int) -> int:
    """What the provider takes at once, at most."""
    return with_tax(_first(offer), tax)


def server_cost(offer: Offer, tax: int) -> int:
    """As many periods as cover three months."""
    periods = -(-MONTHS // offer.months)
    return with_tax(_first(offer) + (periods - 1) * offer.price, tax)


def best_offer(limits: Mapping[str, Any], offers: Iterable[Offer]) -> tuple[Wanted, Offer] | None:
    """Of the operator's list, the lowest later price for one store and one month.

    A size that is not known, or that has no place, is never chosen.
    """
    known = {one.item_id: one for one in offers}
    found = []
    for entry in limits["allowed"]:
        offer = known.get(entry["item_id"])
        if offer is None or offer.memory_mb is None:
            continue
        if places := places_of(offer.memory_mb, limits["most_places"]):
            found.append((offer.price / offer.months / places, Wanted(**entry), offer))
    if not found:
        return None
    _, wanted, offer = min(found, key=lambda one: one[0])
    return wanted, offer


def forbidden(limits: Mapping[str, Any]) -> Refusal | None:
    if missing(dict(limits)):
        return "undecided"
    return None if limits.get("on") else "off"


def fits_nobody(offer: Offer, limits: Mapping[str, Any]) -> bool:
    return offer.memory_mb is not None and places_of(offer.memory_mb, limits["most_places"]) < 1


def in_the_way(
    wanted: Wanted, offer: Offer, limits: Mapping[str, Any], *, month: int, customers: int
) -> tuple[str, ...]:
    """What needs the operator's yes. Nothing means that the program may go on by itself.

    `month` is what this calendar month costs without this order, and `customers` what is free of
    the money that customers have paid.
    """
    bill = bill_of(offer, limits["tax"])
    found = {
        # The limit is for one month, and an offer may be for several.
        "price_above": bill > limits["highest_price"] * offer.months,
        "month_above": month + bill > limits["highest_month"],
        "not_allowed": asdict(wanted) not in limits["allowed"],
        "size_unknown": offer.memory_mb is None,
        "own_money": server_cost(offer, limits["tax"]) > customers,
    }
    return tuple(name for name, is_so in found.items() if is_so)
