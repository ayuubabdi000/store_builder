"""How much work one store may cause at once, and who waits (015, FR-1408, FR-1413, FR-1414).

A page that is kept needs no turn (kept.py). Every other one takes a turn, so that a busy store
cannot fill the program for all others. People who are ordering come first. Only if too many wait
already does a new visitor get a small page of our own, which goes on by itself.
"""

import asyncio
import hashlib
import hmac
import re
import time
from collections import OrderedDict, deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

AT_ONCE = 8  # pages in work at once, for each copy of a store
NEW, INSIDE, SURE, OURS = 0, 1, 2, 3
# How many may wait already when somebody comes. INSIDE says that they have a cart, which anybody
# could say. SURE has one, or was let in before. OURS
# is a test of a new version by Store Builder itself, and needs no turn.
WAIT = {NEW: 40, INSIDE: 80, SURE: 200}
PATIENCE = 15.0  # seconds
RUSH = 60.0  # seconds after somebody had to come back later
LASTS = 15 * 60  # seconds that somebody who was let in does not wait again
MARK = "__Host-in"
SHAPE = re.compile(r"([0-9]{1,12})\.([0-9a-f]{64})")
MOST_KNOWN = 1_000


class Full(Exception):
    """Too many wait already for somebody of this rank."""

    def __init__(self, rank: int) -> None:
        super().__init__("too many wait")
        self.rank = rank


class _Desk:
    def __init__(self) -> None:
        self.working = 0
        self.inside: deque[asyncio.Future[None]] = deque()
        self.new: deque[asyncio.Future[None]] = deque()

    def __len__(self) -> int:
        return len(self.inside) + len(self.new)


class Turns:
    def __init__(
        self, clock: Callable[[], float] = time.monotonic, patience: float = PATIENCE
    ) -> None:
        self._clock, self._patience = clock, patience
        self._desks: dict[str, _Desk] = {}
        self._full: OrderedDict[str, float] = OrderedDict()  # when somebody was sent away

    def waiting(self, store: str) -> int:
        desk = self._desks.get(store)
        return len(desk) if desk else 0

    def empty(self) -> bool:
        return not self._desks

    def rush(self, store: str) -> bool:
        at = self._full.get(store)
        return at is not None and self._clock() - at < RUSH

    @asynccontextmanager
    async def take(self, store: str, rank: int, copies: int = 1) -> AsyncIterator[None]:
        """Waits for a turn, or raises Full."""
        desk = self._desks.setdefault(store, _Desk())
        if desk.working < AT_ONCE * copies and not len(desk):
            desk.working += 1
        else:
            await self._wait(store, desk, rank)
        try:
            yield
        finally:
            self._next(store, desk)

    async def _wait(self, store: str, desk: _Desk, rank: int) -> None:
        if len(desk) >= WAIT[rank]:
            raise self._send_away(store, rank)
        turn: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        row = desk.new if rank == NEW else desk.inside
        row.append(turn)
        try:
            async with asyncio.timeout(self._patience):
                await turn
        except BaseException as problem:
            if turn in row:
                row.remove(turn)
            elif turn.done() and not turn.cancelled():
                self._next(store, desk)  # it was given at the very moment of leaving
            if isinstance(problem, TimeoutError):
                raise self._send_away(store, rank) from None
            raise

    def _send_away(self, store: str, rank: int) -> Full:
        self._full.pop(store, None)
        self._full[store] = self._clock()
        if len(self._full) > MOST_KNOWN:
            self._full.popitem(last=False)
        return Full(rank)

    def _next(self, store: str, desk: _Desk) -> None:
        """Gives the turn to the next one, or back."""
        while row := desk.inside or desk.new:
            turn = row.popleft()
            if not turn.done():
                turn.set_result(None)
                return
        desk.working -= 1
        if not desk.working:
            del self._desks[store]


class Mark:
    """Says until when somebody does not wait again. It holds a time and nothing about them."""

    def __init__(self, secret: bytes) -> None:
        self._secret = secret

    def _seal(self, store: str, until: int) -> str:
        text = f"in\n{store}\n{until}".encode()
        return hmac.new(self._secret, text, hashlib.sha256).hexdigest()

    def make(self, store: str, now: float) -> str:
        until = int(now) + LASTS
        return f"{until}.{self._seal(store, until)}"

    def ok(self, store: str, given: str, now: float) -> bool:
        found = SHAPE.fullmatch(given)
        if found is None or int(found[1]) <= now:
            return False
        return hmac.compare_digest(found[2], self._seal(store, int(found[1])))
