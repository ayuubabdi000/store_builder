"""The purses of one account, and what is written down about them (008, FR-703, FR-705).

This only calculates. CreditData in core/database.py reads and saves it, all or nothing.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

Purse = dict[str, Any]
Part = dict[str, Any]  # {"id": the purse, "amount": how much of it}
Kind = Literal["month", "bought", "given"]
AGAIN = timedelta(days=7)  # for credits that come back when their purse has ended


class NoCredits(Exception):
    """Too few are left. Nothing was changed."""

    def __init__(self, price: int, left: int) -> None:
        super().__init__(f"{price} needed, {left} left")
        self.price, self.left = price, left


class NoPlan(Exception):
    """No plan runs, so credits cannot be used. Bought ones wait."""


@dataclass
class Ledger:
    """Each change of the purses writes one entry. Nothing else may change them."""

    account_id: UUID
    now: datetime
    purses: list[Purse] = field(default_factory=list)
    turn: int = 0  # the number of the newest entry
    entries: list[dict[str, Any]] = field(default_factory=list)
    empty_ended: bool = False  # an empty purse went away, which needs no entry

    @property
    def left(self) -> int:
        return sum(one["left"] for one in self.purses)

    def _write(self, what: str, amount: int, key: str, about: dict[str, Any]) -> None:
        self.turn += 1
        entry = {
            "_id": uuid4(),
            "key": key,
            "account_id": self.account_id,
            "turn": self.turn,
            "at": self.now,
            "what": what,
            "amount": amount,
            "after": self.left,
        }
        self.entries.append(entry | about)

    def end_over(self) -> None:
        """Takes away what has ended. Empty ones stay until then, because work can give back."""
        for one in sorted(self.purses, key=lambda one: one["until"]):
            if one["until"] <= self.now:
                self.purses.remove(one)
                self.empty_ended |= not one["left"]
                if one["left"]:
                    self._write("ended", -one["left"], f"ended:{one['id']}", {})

    def add(self, kind: Kind, amount: int, until: datetime, key: str, **about: Any) -> None:
        self._put(kind, _real(amount), until)
        self._write(kind, amount, key, about)

    def _put(self, kind: Kind, amount: int, until: datetime) -> None:
        one = {"id": uuid4(), "kind": kind, "left": amount, "began": self.now, "until": until}
        self.purses.append(one)

    def _take(self, amount: int) -> list[Part]:
        """Monthly ones first, and then always what ends the soonest."""
        if _real(amount) > self.left:
            raise NoCredits(amount, self.left)
        parts = []
        for one in sorted(self.purses, key=lambda one: (one["kind"] != "month", one["until"])):
            if part := min(amount, one["left"]):
                one["left"] -= part
                amount -= part
                parts.append({"id": one["id"], "amount": part})
        return parts

    def hold(self, amount: int, key: str, **about: Any) -> list[Part]:
        """From which purses it was taken, so that exactly these can get it back."""
        parts = self._take(amount)
        self._write("held", -amount, key, about)
        return parts

    def remove(self, amount: int, key: str, **about: Any) -> None:
        self._take(amount)
        self._write("removed", -amount, key, about)

    def back(self, parts: Sequence[Part], key: str, **about: Any) -> None:
        homeless = 0
        for part in parts:
            home = next((one for one in self.purses if one["id"] == part["id"]), None)
            if home:
                home["left"] += part["amount"]
            else:
                homeless += part["amount"]
        if homeless:
            self._shelter(homeless)
        self._write("back", _real(sum(part["amount"] for part in parts)), key, about)

    def _shelter(self, amount: int) -> None:
        """At most one new purse a day, however much work fails."""
        until = self.now + AGAIN
        for one in self.purses:
            fits = until - timedelta(days=1) < one["until"] <= until + timedelta(days=1)
            if one["kind"] == "given" and fits:
                one["left"] += amount
                one["until"] = max(one["until"], until)
                return
        self._put("given", amount, until)


def split(parts: Sequence[Part], back: int) -> tuple[list[Part], list[Part]]:
    """What stays taken, and what goes back. What was taken last goes back first."""
    kept: list[Part] = []
    returned: list[Part] = []
    for part in reversed(parts):
        some = min(back, part["amount"])
        back -= some
        if some:
            returned.append({"id": part["id"], "amount": some})
        if rest := part["amount"] - some:
            kept.insert(0, {"id": part["id"], "amount": rest})
    if back:
        raise ValueError("More cannot go back than was taken.")
    return kept, returned


def _real(amount: int) -> int:
    if amount <= 0:
        raise ValueError("A change of credits is at least one credit.")
    return amount
