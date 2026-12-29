"""Counts how many people looked at a store, and follows nobody (006, FR-518, FR-519).

A visitor is recognized for one day and one store, by a fingerprint of address and browser. It is
made with a random number that is only in memory and is thrown away at midnight. Only sums are ever
saved, so nobody can find out later who came, not even with a copy of the database. After a restart
in the middle of a day, some people count twice.
"""

import hashlib
import hmac
import re
import secrets
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from store_builder.core.database import HostedData

Stage = Literal["visitors", "looked", "carts", "orders"]
STAGES: tuple[Stage, ...] = ("visitors", "looked", "carts", "orders")
PRODUCT = re.compile(r"/products/([a-z0-9-]{1,140})")
# Programs that say who they are, and the ones that make previews of links for messengers.
PROGRAMS = re.compile(
    r"bot\b|bot/|crawl|spider|slurp|preview|facebookexternalhit|whatsapp|telegram|curl|wget|python"
    r"|headless|lighthouse|monitor|uptime|scanner|http-client|okhttp|java/|go-http|axios|node",
    re.IGNORECASE,
)
MOST_KNOWN = 200_000  # fingerprints of one day, for all stores together. Then only sums go on.


@dataclass
class Sums:
    """What has to be added to a store's day."""

    stages: Counter[str] = field(default_factory=Counter)
    products: Counter[str] = field(default_factory=Counter)  # by the last part of the address


class Visitors:
    def __init__(self, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._clock = clock
        self._day = ""
        self._number = b""
        self._known: set[bytes] = set()
        self._waiting: dict[tuple[UUID, str], Sums] = {}

    def _today(self) -> str:
        day = f"{self._clock():%Y-%m-%d}"
        if day != self._day:
            # From here on, nobody can say whether somebody came yesterday.
            self._day, self._number, self._known = day, secrets.token_bytes(32), set()
        return day

    def _is_new(self, store_id: UUID, person: str, stage: str) -> bool:
        text = f"{stage}\n{person}".encode()
        seen = hmac.digest(self._number, store_id.bytes + text, hashlib.sha256)[:12]
        if seen in self._known:
            return False
        if len(self._known) < MOST_KNOWN:
            self._known.add(seen)
        return True

    def note(self, store_id: UUID, person: str | None, stage: Stage, product: str = "") -> None:
        """`person` is address and browser. None if it cannot be known, or is a program."""
        if person is None:
            return
        day = self._today()
        sums = self._waiting.setdefault((store_id, day), Sums())
        # Whoever does something later on has visited too, also after a restart.
        for one in dict.fromkeys(("visitors", stage)):
            if self._is_new(store_id, person, one):
                sums.stages[one] += 1
        if product and self._is_new(store_id, person, f"product {product}"):
            sums.products[product] += 1
        if not sums.stages and not sums.products:
            del self._waiting[store_id, day]

    def take(self) -> dict[tuple[UUID, str], Sums]:
        """Everything that waits to be saved. It is counted from zero afterwards."""
        self._today()
        taken, self._waiting = self._waiting, {}
        return taken

    async def save(self, hosted: HostedData) -> None:
        """Only sums leave the memory."""
        taken = self.take()
        while taken:
            (store_id, day), sums = next(iter(taken.items()))
            opened = {f"products.{slug}": count for slug, count in sums.products.items()}
            try:
                await hosted.add_visits(store_id, day, {**sums.stages, **opened})
            except Exception:
                self.give_back(taken)
                raise
            del taken[store_id, day]

    def give_back(self, taken: Mapping[tuple[UUID, str], Sums]) -> None:
        """It could not be saved. The next try adds it."""
        for key, sums in taken.items():
            mine = self._waiting.setdefault(key, Sums())
            mine.stages += sums.stages
            mine.products += sums.products


def person_of(address: str | None, headers: Mapping[str, str]) -> str | None:
    """Address and browser together, only for making a fingerprint. Nothing keeps this text."""
    agent = headers.get("user-agent", "")
    if address is None or not agent or PROGRAMS.search(agent):
        return None
    return f"{address}\n{agent}"


def is_page(headers: Mapping[str, str]) -> bool:
    """Whether a person opens a page now. Browsers also load pages in advance, just in case."""
    if headers.get("next-router-prefetch") or headers.get("next-router-segment-prefetch"):
        return False
    if "prefetch" in headers.get("purpose", "") + headers.get("sec-purpose", ""):
        return False
    # A page of its own, or the next one inside a store that is open already.
    wanted = headers.get("sec-fetch-dest", "document")
    return wanted in ("document", "iframe") or headers.get("rsc") == "1"


def product_in(path: str) -> str:
    found = PRODUCT.fullmatch(path)
    return found[1] if found else ""
