"""Limits how often anyone may read the public catalog, so that one visitor cannot slow it for all.

Counted in memory, because the API is one program. A second copy of it would need shared counts.
"""

import time
from collections import Counter as Counts
from collections.abc import Callable

from fastapi import Request

from store_builder.core.errors import AppError

WINDOW = 60  # seconds
# A published store reads the catalog from its own server, so one address stands for many shoppers.
MOST_PER_CLIENT = 1_500
MOST_PER_STORE = 3_000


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


async def limit_visits(public_id: str, request: Request) -> None:
    visits: Counter = request.app.state.visits
    client = request.client.host if request.client else "unknown"
    # The client comes first, so that a refused one cannot use up what a store has.
    if not visits.allows(f"client {client}", MOST_PER_CLIENT) or not visits.allows(
        f"store {public_id}", MOST_PER_STORE
    ):
        raise AppError(429, "too_many_visits", "Too many visits.", "Try again in a minute.")
