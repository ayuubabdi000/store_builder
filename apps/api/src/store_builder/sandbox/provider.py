"""Runs a store's code where it can do no harm (NFR-004, NFR-005).

A sandbox has no network at all. Files and requests go in as lines of JSON, and results come out
the same way. Whatever comes out is untrusted, because the store's code may have written it.
"""

import asyncio
import json
import logging
import os
from collections import deque
from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from typing import Any, Literal, Protocol
from uuid import uuid4

from store_builder.core.config import Settings

logger = logging.getLogger(__name__)
Program = Literal["check", "preview", "shop"]  # "shop" is a preview that shoppers see
# Published stores on one server. Each really uses about half of its memory limit. Read directly,
# because the runner has no other settings.
MOST_SHOPS = int(os.environ.get("MOST_SHOPS") or 6)
MOST_LINE = 16_000_000  # bytes in one message
FOLDER = "rw,noexec,nosuid,nodev,uid=1000,gid=1000"
LIMITS = [
    "--network=none",
    "--read-only",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--user=node",
    "--pids-limit=256",
    "--cpus=2",
    "--cpu-shares=256",  # a quarter of the turn that other programs on the server get
    "--oom-score-adj=1000",  # if the server runs out of memory, these end first
    f"--tmpfs=/app/work:{FOLDER},size=512m",
    f"--tmpfs=/tmp:{FOLDER},size=64m",
]


MEMORY: Mapping[Program, str] = {"check": "2g", "preview": "2g", "shop": "1g"}


class SandboxUnavailable(Exception):
    """No sandbox can be started. The store itself is not to blame."""


class SandboxBroken(Exception):
    """The sandbox said something that makes no sense, so nothing from it is used."""


class Box(Protocol):
    """One running sandbox."""

    async def send(self, message: Mapping[str, Any]) -> None: ...

    async def receive(self) -> dict[str, Any] | None:
        """The next message, or None once the sandbox has ended."""


class SandboxProvider(Protocol):
    def open(self, program: Program) -> AbstractAsyncContextManager[Box]:
        """Starts a new sandbox, and deletes it with everything in it at the end."""


class _DockerBox:
    def __init__(self, process: asyncio.subprocess.Process) -> None:
        self._process = process
        self._notes: deque[bytes] = deque(maxlen=5)  # why Docker itself could not start it
        self._reading_notes = asyncio.create_task(self._read_notes())

    async def _read_notes(self) -> None:
        assert self._process.stderr  # noqa: S101 (opened with a pipe)
        while part := await self._process.stderr.read(1000):
            self._notes.append(part)

    async def send(self, message: Mapping[str, Any]) -> None:
        assert self._process.stdin  # noqa: S101 (opened with a pipe)
        # If the sandbox has ended, receive() says so.
        with suppress(ConnectionError):
            self._process.stdin.write(json.dumps(message).encode() + b"\n")
            await self._process.stdin.drain()

    async def receive(self) -> dict[str, Any] | None:
        assert self._process.stdout  # noqa: S101 (opened with a pipe)
        try:
            line = await self._process.stdout.readline()
            message = json.loads(line) if line else None
        except ValueError as problem:  # too long, or not JSON
            raise SandboxBroken("unreadable message") from problem
        if message is None and not line:
            # 125 to 127 mean that the container never started.
            if await self._process.wait() in (125, 126, 127):
                await self._reading_notes
                raise SandboxUnavailable(b"".join(self._notes).decode(errors="replace")[:300])
            return None
        if not isinstance(message, dict):
            raise SandboxBroken("not a message")
        return message

    async def close(self) -> None:
        self._reading_notes.cancel()
        if self._process.stdin:
            self._process.stdin.close()  # the programs end when nothing more can arrive


class DockerSandbox:
    """Containers on this computer.

    A plain container shares the computer's core with everything else on it, so a hosted copy of
    Store Builder must name a stronger `runtime`, such as gVisor's "runsc".
    """

    def __init__(self, image: str, runtime: str = "") -> None:
        self._image = image
        self._runtime = [f"--runtime={runtime}"] if runtime else []

    @asynccontextmanager
    async def open(self, program: Program) -> AsyncIterator[Box]:
        name = f"store-builder-{program}-{uuid4().hex}"
        # Nothing from our own environment is passed on, and the image is never downloaded.
        command = ["run", "--rm", "--interactive", "--init", "--pull=never", f"--name={name}"]
        memory = [f"--memory={MEMORY[program]}", f"--memory-swap={MEMORY[program]}"]
        script = "checks/check.mjs" if program == "check" else "checks/preview.mjs"
        command += [*LIMITS, *memory, *self._runtime, self._image, "node", script]
        pipe = asyncio.subprocess.PIPE
        try:
            process = await asyncio.create_subprocess_exec(
                "docker", *command, stdin=pipe, stdout=pipe, stderr=pipe, limit=MOST_LINE
            )
        except OSError as problem:
            raise SandboxUnavailable("Docker is not installed") from problem
        box = _DockerBox(process)
        try:
            yield box
        finally:
            await box.close()
            await _remove(name, process)


async def _remove(name: str, process: asyncio.subprocess.Process) -> None:
    nothing = asyncio.subprocess.DEVNULL
    remover = await asyncio.create_subprocess_exec(
        "docker", "rm", "--force", name, stdout=nothing, stderr=nothing
    )
    try:
        async with asyncio.timeout(20):
            await remover.wait()
            await process.wait()
    except TimeoutError:
        logger.warning("a sandbox was slow to stop", extra={"sandbox": name})
        with suppress(ProcessLookupError):
            process.kill()


class _RemoteBox:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._reader, self._writer = reader, writer

    async def send(self, message: Mapping[str, Any]) -> None:
        # If the sandbox has ended, receive() says so.
        with suppress(ConnectionError):
            self._writer.write(json.dumps(message).encode() + b"\n")
            await self._writer.drain()

    async def receive(self) -> dict[str, Any] | None:
        try:
            line = await self._reader.readline()
            answer: dict[str, Any] = (
                json.loads(line) if line else {"unavailable": "the runner stopped"}
            )
        except (ValueError, ConnectionError) as problem:
            raise SandboxBroken("unreadable message") from problem
        # The runner wraps what the sandbox said, so a store cannot pretend to be the runner.
        if "message" in answer:
            message: dict[str, Any] = answer["message"]
            return message
        if "unavailable" in answer:
            raise SandboxUnavailable(answer["unavailable"])
        if "broken" in answer:
            raise SandboxBroken(answer["broken"])
        return None


class RemoteSandbox:
    """Sandboxes that sandbox/runner.py starts for us, because controlling Docker means
    controlling the whole server."""

    def __init__(self, address: str) -> None:
        self._host, _, port = address.rpartition(":")
        self._port = int(port)

    @asynccontextmanager
    async def open(self, program: Program) -> AsyncIterator[Box]:
        try:
            reader, writer = await asyncio.open_connection(
                self._host, self._port, limit=2 * MOST_LINE
            )
        except OSError as problem:
            raise SandboxUnavailable("the sandbox runner does not answer") from problem
        box = _RemoteBox(reader, writer)
        try:
            await box.send({"program": program})
            yield box
        finally:
            writer.close()  # the runner then removes the sandbox


def open_sandboxes(settings: Settings) -> SandboxProvider:
    if settings.sandbox_provider == "runner":
        return RemoteSandbox(settings.sandbox_runner)
    return DockerSandbox(settings.sandbox_image, settings.sandbox_runtime)
