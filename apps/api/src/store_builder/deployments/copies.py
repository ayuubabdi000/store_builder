"""Keeps published stores running: each on the server of its place, in one or several copies.

Copies are the same version of the same store, beside each other (015, R5). When a store gets more
or fewer of them, or another server, the new ones start first and the old ones leave afterwards.
So nobody finds a closed door, and nobody ever sees two versions (R7).
"""

import asyncio
import logging
import time
from collections import Counter as Count
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from uuid import UUID

from store_builder.core.config import Settings
from store_builder.core.database import Hosted, HostedData, SignData
from store_builder.deployments.smoke import STAMP, stamp
from store_builder.hosting.capacity import MAIN
from store_builder.previews.running import LONGEST_PAGE, Preview
from store_builder.sandbox.provider import (
    Box,
    Program,
    SandboxProvider,
    SandboxUnavailable,
    other_server,
)

logger = logging.getLogger(__name__)
RETRY = 30.0  # seconds before a store is started again
SIGN = 20.0  # seconds between signs of life
LONGEST_CLOSED = 5 * 60.0  # seconds until a store that does not open is trouble
STARTING = 2  # at once on each server, because building takes the most work
Server = UUID | str


class NoWay:
    """A server that cannot be reached with our settings. Its stores wait, and run nowhere else."""

    def __init__(self, reason: str) -> None:
        self._reason = reason

    @asynccontextmanager
    async def open(self, program: Program) -> AsyncIterator[Box]:
        raise SandboxUnavailable(self._reason)
        yield


def way_to(settings: Settings, one: Hosted) -> SandboxProvider:
    try:
        return other_server(settings, one.server_id, one.address)
    except SandboxUnavailable as problem:
        return NoWay(str(problem))


@dataclass(frozen=True)
class Copy:
    shop: Preview
    server: Server
    started: float

    @property
    def open(self) -> bool:
        return self.shop.state == "ready"

    @property
    def broken(self) -> bool:
        return self.shop.state in ("failed", "ended")


def places_of(one: Hosted) -> dict[Server, tuple[str | None, int]]:
    """The servers that it should run on now, with their address and how many copies."""
    found: dict[Server, tuple[str | None, int]] = {one.server_id: (one.address, one.copies)}
    if one.moving:
        server, address, copies = one.moving
        found[server] = (address, copies)
    return found


class Shops:
    """Runs exactly the stores that the database asks for."""

    def __init__(
        self,
        hosted: HostedData,
        sandboxes: SandboxProvider,  # on the main server
        signs: SignData | None = None,
        door: Callable[[Hosted], SandboxProvider] | None = None,  # to any other one
    ) -> None:
        self._hosted, self._sandboxes, self._signs = hosted, sandboxes, signs
        self._door = door or (lambda _: NoWay("only the main server is known"))
        self._closed_since: dict[UUID, float] = {}  # published stores that are not open
        self._signed = 0.0
        self._running: dict[UUID, list[Copy]] = {}
        self._leaving: set[asyncio.Task[None]] = set()

    def get(self, deployment_id: UUID) -> Preview | None:
        """The open copy with the least work, or else one that says how it is."""
        copies = self._running.get(deployment_id, [])
        if ready := [one.shop for one in copies if one.open]:
            return min(ready, key=lambda shop: shop.busy)
        starting = [one.shop for one in copies if one.shop.state == "starting"]
        return next(iter(starting or [one.shop for one in copies]), None)

    def ready(self, deployment_id: UUID) -> int:
        """How many copies are open."""
        return sum(one.open for one in self._running.get(deployment_id, []))

    async def arrange(self) -> None:
        wanted = await self._hosted.wanted()
        self._note_closed(wanted)
        now = time.monotonic()
        known = {one.deployment_id for one in wanted}
        for gone in [key for key in self._running if key not in known]:
            for copy in self._running.pop(gone):
                self._leave(copy.shop)
        for one in wanted:
            await self._note_moved(one)
            self._let_go(one)
        # One server that is slow does not hold up the stores of the others.
        starting = Count(
            copy.server
            for copies in self._running.values()
            for copy in copies
            if copy.shop.state == "starting"
        )
        missing = [
            (not one.live, number, turn, server, address)
            for turn, one in enumerate(wanted)
            for server, (address, copies) in places_of(one).items()
            for number in range(self._alive(one, server, now), copies)
        ]
        # Published stores first, and the first copy of each before the second one of any.
        for _, _, turn, server, address in sorted(missing, key=lambda one: one[:3]):
            if starting[server] < STARTING:
                starting[server] += 1
                self._start(wanted[turn], server, address, now)

    def _alive(self, one: Hosted, server: Server, now: float) -> int:
        """How many copies are there, also counting those that may not be tried again yet."""
        copies = [
            copy for copy in self._running.get(one.deployment_id, []) if copy.server == server
        ]
        broken = [copy for copy in copies if copy.broken]
        if not one.live and any(copy.shop.state == "failed" for copy in broken):
            return len(copies)  # its publish job is told, and gives up
        again = [copy for copy in broken if now - copy.started >= RETRY]
        return len(copies) - len(again)

    def _start(self, one: Hosted, server: Server, address: str | None, now: float) -> None:
        copies = self._running.setdefault(one.deployment_id, [])
        for copy in copies:
            if copy.server == server and copy.broken and now - copy.started >= RETRY:
                copies.remove(copy)
                break
        there = replace(one, server_id=server, address=address)
        sandboxes = self._sandboxes if server == MAIN else self._door(there)
        files = {f"public/{STAMP}": stamp(one.public_id, str(one.version_id))}
        shop = Preview(sandboxes, one.store, one.version_id, "shop", files)
        copies.append(Copy(shop, server, now))

    def _let_go(self, one: Hosted) -> None:
        """Copies that are too many, or on a server that is not its own any more."""
        copies, places = self._running.get(one.deployment_id, []), places_of(one)
        seen: Count[Server] = Count()
        stay: list[Copy] = []
        leave: list[Copy] = []
        for copy in sorted(copies, key=lambda copy: not copy.open):  # the open ones stay
            seen[copy.server] += 1
            most = places[copy.server][1] if copy.server in places else 0
            (stay if seen[copy.server] <= most else leave).append(copy)
        if not leave:
            return
        self._running[one.deployment_id] = stay
        for copy in leave:
            if copy.open and any(other.open for other in stay):
                self._retire(copy.shop)
            else:
                self._leave(copy.shop)

    async def _note_moved(self, one: Hosted) -> None:
        if one.moving is None:
            return
        server, _, copies = one.moving
        running = self._running.get(one.deployment_id, [])
        if sum(copy.open for copy in running if copy.server == server) >= copies:
            await self._hosted.has_moved(one.store.store_id, server)
            logger.info("a store has moved", extra={"store_id": one.store.store_id})

    def _note_closed(self, wanted: list[Hosted]) -> None:
        now = time.monotonic()
        self._closed_since = {
            one.deployment_id: self._closed_since.get(one.deployment_id, now)
            for one in wanted
            if one.live and not self.ready(one.deployment_id)
        }

    async def _sign(self) -> None:
        """Only after a good look, so that a program that cannot work counts as stopped."""
        now = time.monotonic()
        if self._signs is None or (self._signed and now - self._signed < SIGN):
            return
        late = any(now - since > LONGEST_CLOSED for since in self._closed_since.values())
        await self._signs.leave("shops", datetime.now(UTC), ["stores"] if late else [])
        self._signed = now

    def _leave(self, shop: Preview) -> None:
        shop.task.cancel()
        self._keep(shop.task)

    def _retire(self, shop: Preview) -> None:
        """It gets no new page, and finishes those that it is making."""

        async def wait() -> None:
            try:
                async with asyncio.timeout(LONGEST_PAGE):
                    while shop.busy:  # noqa: ASYNC110 (a page ends in many ways)
                        await asyncio.sleep(0.05)
            except TimeoutError:
                pass
            finally:
                self._leave(shop)

        self._keep(asyncio.create_task(wait()))

    def _keep(self, task: asyncio.Task[None]) -> None:
        self._leaving.add(task)
        task.add_done_callback(self._leaving.discard)

    async def keep_arranged(self, pause: float) -> None:
        while True:
            try:
                await self.arrange()
                await self._sign()
            except Exception:  # stores that run go on, whatever happens
                logger.exception("could not look for published stores")
            await asyncio.sleep(pause)

    async def close(self) -> None:
        for copies in self._running.values():
            for one in copies:
                self._leave(one.shop)
        while tasks := list(self._leaving):  # one that retires leaves its store behind
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            self._leaving.difference_update(tasks)
