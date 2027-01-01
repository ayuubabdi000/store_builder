"""Gives every store the power that it should have, and moves one away from a full server (015, R8).

It decides only where a store should run. The program that shows stores starts the new copies first,
and says when they are ready (deployments/copies.py). Until then, and if it fails, the store stays
where it is.
"""

import asyncio
import logging
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from store_builder.core.database import AccessData, PlaceData, Record, RequestData, ServerData
from store_builder.hosting.capacity import SEEN

logger = logging.getLogger(__name__)
PAUSE = 60.0  # seconds
BUSY = 70  # percent of all processors
LONG = timedelta(minutes=10)  # so long it has to be busy, before anything moves
LEAST_LOOKS = 8  # in this time, so that a break of ours does not look like a busy server
REST = timedelta(hours=1)  # so long a store stays where it has just come
WEEK = timedelta(days=7)
OFTEN = 10  # minutes in a week in which somebody had to wait
SOON = timedelta(days=14)  # before the paid time of an own server ends


def is_busy(work: list[int]) -> bool:
    return len(work) >= LEAST_LOOKS and min(work) >= BUSY


class Mover:
    def __init__(
        self,
        servers: ServerData,
        places: PlaceData,
        access: AccessData,
        requests: RequestData,
        *,
        most: int,  # places on the main server
        operator: str,  # their email address, or nothing if no email can be sent
    ) -> None:
        self._servers, self._places, self._access = servers, places, access
        self._requests = requests
        self._most, self._operator = most, operator
        self._calmed: dict[Any, datetime] = {}  # when a store last left a server

    async def look(self, now: datetime) -> None:
        if ended := await self._requests.end_old(now):
            logger.info("own servers have ended", extra={"count": ended})
        changed, waiting = await self._places.settle(self._most, now)
        if changed or waiting:
            logger.info("power of stores", extra={"changed": changed, "waiting": waiting})
        work = await self._servers.work_of(now - LONG)
        servers = {one["_id"]: one for one in await self._servers.there()}
        for name, server in servers.items():
            if is_busy(work.get(name, [])):
                await self._relieve(server, servers, work, now)
            elif work.get(name) and work[name][-1] < BUSY:
                await self._servers.is_calm(name)
        if self._operator:  # so emails can be sent
            await self._tell_owners(now)

    async def _tell_owners(self, now: datetime) -> None:
        for store_id in await self._requests.near_end(now + SOON, now):
            await self._access.tell_owner_of("server_ends", store_id)
        if not await self._places.room_to_reserve(now, self._most):
            return  # nobody reads about something that they cannot have
        week = now - WEEK
        for store_id in await self._access.owners_of_busy_stores(week, OFTEN, week, now):
            await self._access.tell_owner_of("store_busy", store_id)

    async def _relieve(
        self, server: Record, servers: Mapping[Any, Record], work: dict[Any, list[int]],
        now: datetime,
    ) -> None:  # fmt: skip
        name = server["_id"]
        await self._tell(server, "busy", now)
        if "only_for" in server:
            return  # its store is alone there, and has all of it
        if now - self._calmed.get(name, now - 2 * LONG) < LONG:
            return  # one has just left. First it must be seen whether that was enough.
        power = await self._places.power(now)
        for store in await self._servers.busiest(now - LONG, name):
            place = await self._places.of(store["_id"])
            if store["_id"] in power.stores or not place or now - place["at"] < REST:
                continue  # a reserved store never moves for others
            share = store["made_ms"] / (LONG.total_seconds() * 10 * server.get("cpus", 1))
            if target := self._target(name, servers, work, share, now):
                if await self._places.move(store["_id"], target, now):
                    self._calmed[name] = now
                    about = {"store_id": store["_id"], "from": str(name), "to": str(target)}
                    logger.warning("a busy store moves", extra=about)
                return
            break  # the busiest one finds nothing, so a smaller one would not help much
        else:
            return
        await self._tell(server, "full", now)

    def _target(
        self, away_from: Any, servers: Mapping[Any, Record], work: dict[Any, list[int]],
        share: float, now: datetime,
    ) -> UUID | str | None:  # fmt: skip
        """The server with the most space that stays below the limit with this store."""
        good = [
            (one["most"] - one["used"], str(name), name)
            for name, one in servers.items()
            if name != away_from
            and one["state"] == "ready"
            and not one.get("trouble")
            and "only_for" not in one
            and one["used"] < one["most"]
            and "seen_at" in one
            and now - one["seen_at"] <= SEEN
            and work.get(name)
            and work[name][-1] + share < BUSY
        ]
        return max(good)[2] if good else None

    async def _tell(self, server: Record, what: str, now: datetime) -> None:
        kind = "busy" if what == "busy" else "full"
        if await self._servers.tell_once(server["_id"], kind, now):  # type: ignore[arg-type]
            logger.warning(f"a server is too {kind}", extra={"server": str(server["_id"])})
            mail = "server_busy" if what == "busy" else "servers_full"
            await self._access.tell_operator(mail, self._operator)


async def keep_moving(mover: Mover, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            await mover.look(datetime.now(UTC))
        except Exception:
            logger.exception("could not look after the power of stores")
        await asyncio.sleep(pause)
