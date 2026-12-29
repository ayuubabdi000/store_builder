"""The book of money for servers (010, FR-901 to FR-904, FR-911). Whole US cents.

It holds words, never money. Owners pay the operator, and the hosting provider charges the
operator's own payment method. This only calculates. HostingData in core/database.py reads and
saves it, all or nothing.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

What = Literal["in", "by_hand", "reserved", "freed", "spent", "back"]


class NotEnough(Exception):
    """Too little is free. Nothing was changed."""

    def __init__(self, needed: int, free: int) -> None:
        super().__init__(f"{needed} needed, {free} free")
        self.needed, self.free = needed, free


def share_of(price_minor: int, share: int) -> int:
    """What a payment brings for servers, rounded down to a cent."""
    if not 1 <= share <= 100:
        raise ValueError("A share is from 1 to 100 percent.")
    return price_minor * share // 100


@dataclass
class Book:
    """Each change writes one entry. Nothing else may change the two sums."""

    now: datetime
    free: int = 0  # below 0 only after money went back, or a bill was higher than expected
    reserved: int = 0
    turn: int = 0  # the number of the newest entry
    entries: list[dict[str, Any]] = field(default_factory=list)

    def _write(self, what: What, amount: int, key: str, about: dict[str, Any]) -> None:
        self.turn += 1
        entry = {
            "_id": uuid4(),
            "key": key,
            "turn": self.turn,
            "at": self.now,
            "what": what,
            "amount": amount,
            "free_after": self.free,
            "reserved_after": self.reserved,
        }
        self.entries.append(entry | about)

    def earn(self, amount: int, key: str, *, by_hand: bool = False, **about: Any) -> None:
        self.free += _real(amount)
        self._write("by_hand" if by_hand else "in", amount, key, about)

    def reserve(self, amount: int, key: str, **about: Any) -> None:
        """The only way to money for a server. It never takes what is not there."""
        if _real(amount) > self.free:
            raise NotEnough(amount, self.free)
        self.free -= amount
        self.reserved += amount
        self._write("reserved", amount, key, about)

    def release(self, amount: int, key: str, **about: Any) -> None:
        self._from_reserved(_real(amount))
        self.free += amount
        self._write("freed", amount, key, about)

    def spend(self, amount: int, key: str, held: int, **about: Any) -> int:
        """What a provider has charged. Returns what stays reserved of `held`.

        A bill that is higher than expected was paid all the same, so the book tells the truth:
        the rest comes from what is free, also below 0. Then nothing more can be reserved.
        """
        used = min(_real(amount), held)
        self._from_reserved(used)
        self.free -= amount - used
        self._write("spent", amount, key, about)
        return held - used

    def back(self, amount: int, key: str, **about: Any) -> None:
        """Money that was given back to an owner. A server that was bought for it stays bought."""
        self.free -= _real(amount)
        self._write("back", amount, key, about)

    def _from_reserved(self, amount: int) -> None:
        if amount > self.reserved:
            raise ValueError("More than was reserved.")
        self.reserved -= amount


def _real(amount: int) -> int:
    if amount <= 0:
        raise ValueError("A change of money is at least one cent.")
    return amount
