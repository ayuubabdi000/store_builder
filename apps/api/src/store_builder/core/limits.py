"""Limits visits, so that one visitor or one busy store cannot slow everything for all.

Counted in memory, because each program runs once. A second copy would need shared counts.
"""

import time
from collections import Counter as Counts
from collections.abc import Callable
from ipaddress import IPv6Address, ip_address, ip_network

from fastapi import Request

from store_builder.core.errors import AppError

WINDOW = 60  # seconds
MOST_PER_CLIENT = 1_500
MOST_PER_STORE = 3_000
# With TRAFFIC on, a store may become famous. What stays is only against a flood (015, FR-1412).
FAMOUS = 20


def of_a_store(most: int, traffic: str) -> int:
    """How often something may happen in one store in a minute, from all visitors together."""
    return most * FAMOUS if traffic == "on" else most


class Counter:
    """How often each name was seen in the current minute."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._window = -1
        self._seen: Counts[str] = Counts()

    def allows(self, name: str, most: int) -> bool:
        window = int(self._clock() // WINDOW)
        if window != self._window:
            self._window, self._seen = window, Counts()
        if self._seen[name] >= most:
            return False
        self._seen[name] += 1
        return True


def visitor_of(request: Request) -> str | None:
    """Who visits a published store, as our own web server names them, or None if it cannot.

    Everybody would share the address of a server of our own. A limit for one person would then
    stop all of them, so such an address counts as unknown.
    """
    named = request.headers.get("x-forwarded-for", "").rpartition(",")[2].strip()
    try:
        address = ip_address(named)
    except ValueError:
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    if not address.is_global:
        return None
    if isinstance(address, IPv6Address):  # a home or a phone gets a whole network of them
        return str(ip_network((address, 64), strict=False).network_address)
    return str(address)


async def limit_visits(public_id: str, request: Request) -> None:
    visits: Counter = request.app.state.visits
    client = request.client.host if request.client else "unknown"
    # The client comes first, so that a refused one cannot use up what a store has.
    if not visits.allows(f"client {client}", MOST_PER_CLIENT) or not visits.allows(
        f"store {public_id}", MOST_PER_STORE
    ):
        raise AppError(429, "too_many_visits", "Too many visits.", "Try again in a minute.")
