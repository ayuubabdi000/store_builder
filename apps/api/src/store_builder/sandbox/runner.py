"""Starts sandboxes for the other programs, and does nothing else.

Whoever controls Docker controls the whole server. So only this small program may, and the others
can ask it for exactly three things: a fresh "check", "preview", or "shop" sandbox. They cannot
choose the image, the limits, or anything else. It must only be reachable from inside the server.

Start from apps/api: python -m store_builder.sandbox.runner
"""

import asyncio
import json
import logging
import os
from contextlib import suppress
from typing import Any, get_args

from store_builder.core.logging import configure_logging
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
PROGRAMS: tuple[Program, ...] = get_args(Program)


class Runner:
    def __init__(
        self, sandboxes: SandboxProvider, most: int = MOST, shops: int = MOST_OPEN_SHOPS
    ) -> None:
        self._sandboxes = sandboxes
        # Counted apart, so that neither can take the places of the other.
        self._free = {True: shops, False: most}

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """One connection is one sandbox. Closing it removes the sandbox."""

        async def say(answer: dict[str, Any]) -> None:
            writer.write(json.dumps(answer).encode() + b"\n")
            await writer.drain()

        try:
            asked = json.loads(await reader.readline())
            named = asked.get("program") if isinstance(asked, dict) else None
            program = next((one for one in PROGRAMS if one == named), None)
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
        except (ConnectionError, ValueError):
            pass  # the other side left, or did not speak our language
        finally:
            writer.close()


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
    runner = Runner(DockerSandbox(image, runtime))
    # Every address inside its own container, which only the worker and the previews can reach.
    server = await asyncio.start_server(runner.serve, "0.0.0.0", PORT, limit=2 * MOST_LINE)  # noqa: S104
    logger.info("sandbox runner started", extra={"image": image, "runtime": runtime})
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
