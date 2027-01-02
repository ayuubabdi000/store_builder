"""Remembers finished pages, files, and photos for a moment (015, FR-1402 to FR-1406).

A store never learns cookies or addresses (previews/pages.py), so its pages cannot be personal, and
one page is right for everybody. Whatever our own code answers, such as the cart, orders, and
private pages, never comes here. All of it is only in memory.
"""

import asyncio
import hashlib
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable, Mapping
from dataclasses import dataclass

PAGE = 10.0  # seconds
PHOTO = 60.0
FILE = 3_600.0  # a file of one version never changes
SHOWN = 5.0  # which version an address shows, and whether the store is open
MB = 1_000_000
MOST_PAGES = 128 * MB
MOST_PHOTOS = 64 * MB
MOST_EACH = 16 * MB  # for one store, so that it cannot take the place of all others
MOST_ONE = 4 * MB  # what is larger is shown, and not kept
MOST_ADDRESSES = 10_000
EXTRA = 500  # bytes, about what one more entry costs


def clock() -> float:
    return time.monotonic()


@dataclass(frozen=True)
class Answer:
    status: int
    headers: Mapping[str, str]
    body: bytes


@dataclass(frozen=True)
class _Entry:
    answer: Answer
    until: float
    size: int


Place = tuple[Hashable, bytes]


class Kept:
    def __init__(
        self,
        clock: Callable[[], float] = clock,
        *,
        most: int = MOST_PAGES,
        most_each: int = MOST_EACH,
        most_one: int = MOST_ONE,
    ) -> None:
        self._clock = clock
        self._most, self._most_each, self._most_one = most, most_each, most_one
        self.size = 0
        self._entries: OrderedDict[Place, _Entry] = OrderedDict()  # the longest unused one first
        self._of: dict[Hashable, OrderedDict[bytes, None]] = {}  # the same, for each store
        self._each: dict[Hashable, int] = {}  # bytes of each store
        self._making: dict[Place, asyncio.Task[Answer]] = {}

    async def get(
        self,
        store: Hashable,
        key: tuple[Hashable, ...],
        make: Callable[[], Awaitable[Answer]],
        lasts: float,
    ) -> Answer:
        """The kept answer, or a new one. Whoever asks while it is made waits for the same one."""
        # A key can hold long headers of a visitor. This is always short.
        place = (store, hashlib.sha256(repr(key).encode()).digest())
        if (entry := self._entries.get(place)) and self._clock() < entry.until:
            self._entries.move_to_end(place)
            self._of[store].move_to_end(place[1])
            return entry.answer
        if (task := self._making.get(place)) is None:
            task = asyncio.create_task(self._make(place, make, lasts))
            self._making[place] = task
            task.add_done_callback(lambda done: self._made(place, done))
        # Somebody who closes the page must not stop it for the others.
        return await asyncio.shield(task)

    async def _make(
        self, place: Place, make: Callable[[], Awaitable[Answer]], lasts: float
    ) -> Answer:
        began = self._clock()  # what it shows was read after this
        answer = await make()
        if answer.status == 200:
            self._keep(place, answer, began + lasts)
        return answer

    def _made(self, place: Place, task: asyncio.Task[Answer]) -> None:
        del self._making[place]
        if not task.cancelled():
            task.exception()  # whoever waited has got it, if anybody still did

    def _keep(self, place: Place, answer: Answer, until: float) -> None:
        self._drop(place)
        size = len(answer.body) + EXTRA
        if len(answer.body) > self._most_one or size > min(self._most, self._most_each):
            return
        store, short = place
        while self._each.get(store, 0) + size > self._most_each:
            self._drop((store, next(iter(self._of[store]))))
        while self._entries and self.size + size > self._most:
            self._drop(next(iter(self._entries)))
        self._entries[place] = _Entry(answer, until, size)
        self._of.setdefault(store, OrderedDict())[short] = None
        self._each[store] = self._each.get(store, 0) + size
        self.size += size

    def _drop(self, place: Place) -> None:
        if (entry := self._entries.pop(place, None)) is None:
            return
        self.size -= entry.size
        store, short = place
        self._each[store] -= entry.size
        del self._of[store][short]
        if not self._of[store]:
            del self._of[store], self._each[store]

    def sweep(self) -> None:
        """Takes out what is over, so that nothing of a deleted store stays in memory."""
        now = self._clock()
        for place in [place for place, entry in self._entries.items() if entry.until <= now]:
            self._drop(place)


class Remembered[T]:
    """Answers of the database that many visits need. If it is away, nothing old is used."""

    def __init__(
        self,
        find: Callable[[str], Awaitable[T]],
        clock: Callable[[], float] = clock,
        *,
        lasts: float = SHOWN,
        most: int = MOST_ADDRESSES,
    ) -> None:
        self._find, self._clock, self._lasts, self._most = find, clock, lasts, most
        self._known: OrderedDict[str, tuple[float, T]] = OrderedDict()
        self._asking: dict[str, asyncio.Task[T]] = {}

    def __len__(self) -> int:
        return len(self._known)

    async def get(self, name: str, *, fresh: bool = False) -> T:
        if not fresh:
            if (known := self._known.get(name)) and self._clock() < known[0]:
                return known[1]
            if task := self._asking.get(name):
                return await asyncio.shield(task)
        task = asyncio.create_task(self._ask(name))
        self._asking[name] = task
        task.add_done_callback(lambda done: self._asked(name, done))
        return await asyncio.shield(task)

    async def _ask(self, name: str) -> T:
        until = self._clock() + self._lasts
        found = await self._find(name)
        # An older question that took longer must not replace a newer answer.
        if (known := self._known.get(name)) is None or known[0] <= until:
            self._known.pop(name, None)
            self._known[name] = (until, found)
        while len(self._known) > self._most:
            self._known.popitem(last=False)
        return found

    def _asked(self, name: str, task: asyncio.Task[T]) -> None:
        if self._asking.get(name) is task:
            del self._asking[name]
        if not task.cancelled():
            task.exception()
