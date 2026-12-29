"""Starts sandboxes for the other programs, and does nothing else.

Whoever controls Docker controls the whole server. So only this small program may, and the others
can ask it for exactly three things: a fresh "check", "preview", or "shop" sandbox, and how the
server is doing. They cannot choose the image, the limits, or anything else.

On the main server it must only be reachable from inside. On another server RUNNER_SECRET is set:
then only who knows it gets in, and only published stores run there (010).

Start from apps/api: python -m store_builder.sandbox.runner
"""

import asyncio
import json
import logging
import os
import shutil
from contextlib import suppress
from pathlib import Path
from typing import Any, get_args

from store_builder.core.logging import configure_logging, hide
from store_builder.sandbox.door import DoorClosed, keep_awake, standing_guard
from store_builder.sandbox.provider import (
    MOST_LINE,
    MOST_SHOPS,
    Box,
    DockerSandbox,
    Program,
    SandboxBroken,
    SandboxProvider,
    SandboxUnavailable,
)

logger = logging.getLogger(__name__)
# Checks and previews at once, because each may use 2 GB of memory.
MOST = int(os.environ.get("MOST_SANDBOXES") or 4)
MOST_OPEN_SHOPS = MOST_SHOPS + 2  # two more, for new versions that are being tested
PORT = 8002
DOOR = 8443  # on another server
PROC = Path("/proc")  # the system's own numbers, of the whole server also inside a container
PROGRAMS: tuple[Program, ...] = get_args(Program)


def look_at(proc: Path, disk: Path) -> dict[str, int]:
    """Rounded up where a server gets nothing new above a limit."""
    lines = (proc / "meminfo").read_text(encoding="ascii").splitlines()
    kb = {name: int(rest.split()[0]) for name, _, rest in (one.partition(":") for one in lines)}
    space, cpus = shutil.disk_usage(disk), os.cpu_count() or 1
    busy = float((proc / "loadavg").read_text(encoding="ascii").split()[0])
    return {
        "memory": _percent(kb["MemTotal"] - kb["MemAvailable"], kb["MemTotal"]),
        "disk": _percent(space.total - space.free, space.total),
        "load": round(100 * busy / cpus),
        "memory_mb": kb["MemTotal"] // 1024,
        "disk_mb": space.total // 1024**2,
        "cpus": cpus,
    }


def _percent(part: int, whole: int) -> int:
    return min(100, -(-100 * part // whole))


class Runner:
    def __init__(
        self,
        sandboxes: SandboxProvider,
        most: int = MOST,
        shops: int = MOST_OPEN_SHOPS,
        *,
        programs: tuple[Program, ...] = PROGRAMS,
        version: str = "",
    ) -> None:
        self._sandboxes = sandboxes
        self._programs, self._shops, self._version = programs, shops, version
        # Counted apart, so that neither can take the places of the other.
        self._free = {True: shops, False: most}

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """One connection is one sandbox. Closing it removes the sandbox."""

        async def say(answer: dict[str, Any]) -> None:
            writer.write(json.dumps(answer).encode() + b"\n")
            await writer.drain()

        try:
            asked = json.loads(await reader.readline())
            if not isinstance(asked, dict):
                return
            if asked.get("ask") == "look":
                return await say(self._look())
            named = asked.get("program")
            program = next((one for one in self._programs if one == named), None)
            if program is None:
                return
            kind = program == "shop"
            if self._free[kind] <= 0:
                return await say({"unavailable": "too many sandboxes are open"})
            self._free[kind] -= 1
            try:
                async with self._sandboxes.open(program) as box:
                    await _connect(reader, box, say)
            finally:
                self._free[kind] += 1
        except SandboxUnavailable as problem:
            logger.warning("no sandbox", extra={"reason": str(problem)})
            with suppress(ConnectionError):
                await say({"unavailable": str(problem)})
        except SandboxBroken as problem:
            with suppress(ConnectionError):
                await say({"broken": str(problem)})
        except (OSError, ValueError):
            pass  # the other side left, or did not speak our language
        finally:
            writer.close()

    def _look(self) -> dict[str, Any]:
        try:
            numbers = look_at(PROC, Path("/"))
        except (OSError, KeyError, ValueError, IndexError):
            logger.exception("the numbers of the server cannot be read")
            return {"unavailable": "no numbers"}
        count = {"open": self._shops - self._free[True], "most": self._shops}
        return {"look": {**numbers, **count, "version": self._version}}


async def listen(runner: Runner, secret: str, host: str, port: int) -> asyncio.Server:
    """The door of another server. Nothing is read before the other side has proven itself."""

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        keep_awake(writer.get_extra_info("socket"))
        await runner.serve(reader, writer)

    return await asyncio.start_server(
        serve,
        host,
        port,
        limit=2 * MOST_LINE,
        ssl=standing_guard(secret),
        ssl_handshake_timeout=10,
    )


async def _connect(reader: asyncio.StreamReader, box: Box, say: Any) -> None:
    async def inwards() -> None:
        while line := await reader.readline():
            message = json.loads(line)
            if isinstance(message, dict):
                await box.send(message)

    async def outwards() -> None:
        while (message := await box.receive()) is not None:
            await say({"message": message})
        await say({"end": True})

    tasks = {asyncio.create_task(inwards()), asyncio.create_task(outwards())}
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.wait(tasks)


async def main() -> None:
    # Read directly, so that this program never holds the database address or any other secret.
    image, runtime = os.environ["SANDBOX_IMAGE"], os.environ["SANDBOX_RUNTIME"]
    if not runtime:
        raise SystemExit("SANDBOX_RUNTIME must name a stronger runtime, such as runsc.")
    configure_logging()
    sandboxes, version = DockerSandbox(image, runtime), image.rpartition(":")[2]
    # Set but empty is a mistake, and must not open the other door, which asks for no secret.
    if (secret := os.environ.get("RUNNER_SECRET")) is not None:
        hide(secret)
        # One more than there are places, for a new version that is being tested.
        guard = Runner(sandboxes, shops=MOST_SHOPS + 1, programs=("shop",), version=version)
        try:
            server = await listen(guard, secret, "0.0.0.0", DOOR)  # noqa: S104
        except DoorClosed as problem:
            raise SystemExit(f"RUNNER_SECRET: {problem}") from None
    else:
        runner = Runner(sandboxes, version=version)
        # Every address inside its own container, which only the worker and previews can reach.
        server = await asyncio.start_server(runner.serve, "0.0.0.0", PORT, limit=2 * MOST_LINE)  # noqa: S104
    logger.info("sandbox runner started", extra={"image": image, "runtime": runtime})
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
