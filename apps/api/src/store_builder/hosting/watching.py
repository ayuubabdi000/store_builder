"""Looks at every server, so that a full or silent one is noticed (010, FR-905, FR-906).

It only writes down what it sees. A server in trouble gets no new store, and its stores stay.
"""

import asyncio
import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any, Protocol

from store_builder.core.config import Settings
from store_builder.core.database import PlaceData, ServerData
from store_builder.hosting.capacity import FULL, MAIN, SEEN
from store_builder.sandbox.provider import (
    Look,
    RemoteSandbox,
    SandboxUnavailable,
    other_server,
)

logger = logging.getLogger(__name__)
PAUSE = 60.0  # seconds. So one lost answer does not make a look older than SEEN.
LONGEST = 30.0  # seconds for one server


class Way(Protocol):
    async def look(self) -> Look: ...


def way_in(settings: Settings) -> Callable[[Mapping[str, Any]], RemoteSandbox | None]:
    """None for the main server while it has no Runner, as on a computer for building."""

    def way(server: Mapping[str, Any]) -> RemoteSandbox | None:
        if server["_id"] != MAIN:
            return other_server(settings, server["_id"], server.get("address"))
        runner = settings.sandbox_provider == "runner"
        return RemoteSandbox(settings.sandbox_runner) if runner else None

    return way


def trouble_in(look: Look) -> str | None:
    if look.memory > FULL:
        return "memory"
    return "disk" if look.disk > FULL else None


class Watcher:
    def __init__(
        self,
        servers: ServerData,
        places: PlaceData,
        way: Callable[[Mapping[str, Any]], Way | None],
        *,
        most: int,  # places on the main server
        since: datetime,  # when we began. While we were away, nobody could answer.
        patience: float = LONGEST,
    ) -> None:
        self._servers, self._places, self._way = servers, places, way
        self._most, self._since, self._patience = most, since, patience

    async def look(self, now: datetime) -> None:
        """All at the same time, so that a slow one holds up nobody."""
        there = await self._servers.there()
        if all(one["_id"] != MAIN for one in there):
            await self._places.begin(self._most, now)
            there = await self._servers.there()
        await asyncio.gather(*(self._look_at(one, now) for one in there))

    async def _look_at(self, server: Mapping[str, Any], now: datetime) -> None:
        name, before = server["_id"], server.get("trouble")
        about = {"server": str(name)}
        try:
            try:
                way = self._way(server)
                if way is None:
                    return
                async with asyncio.timeout(self._patience):
                    look = await way.look()
            except (SandboxUnavailable, TimeoutError) as problem:
                logger.info("a server did not answer", extra={**about, "reason": str(problem)})
                if now - max(server.get("seen_at", self._since), self._since) <= SEEN:
                    return
                trouble: str | None = "silent"
                await self._servers.silent(name)
            else:
                trouble = trouble_in(look)
                await self._servers.saw(name, look.model_dump(), trouble, now)
            if trouble and trouble != before:
                logger.warning("a server is in trouble", extra={**about, "trouble": trouble})
            elif before and not trouble:
                logger.info("a server is well again", extra=about)
        except Exception:
            logger.exception("could not look at a server", extra=about)


async def keep_watching(watcher: Watcher, pause: float = PAUSE) -> None:
    """Runs until it is cancelled."""
    while True:
        try:
            await watcher.look(datetime.now(UTC))
        except Exception:
            logger.exception("could not look at the servers")
        await asyncio.sleep(pause)
