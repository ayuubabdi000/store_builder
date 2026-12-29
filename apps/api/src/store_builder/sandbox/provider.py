"""Runs a store's code where it can do no harm (NFR-004, NFR-005).

A sandbox has no network at all. Files and requests go in as lines of JSON, and results come out
the same way. Whatever comes out is untrusted, because the store's code may have written it.
"""

import asyncio
import json
import logging
import os
from collections import deque
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from typing import Annotated, Any, Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError

from store_builder.core.config import Settings
from store_builder.sandbox.door import DoorClosed, going_in, keep_awake, secrets_of

logger = logging.getLogger(__name__)
Program = Literal["check", "preview", "shop"]  # "shop" is a preview that shoppers see
# Published stores on one server. Each really uses about half of its memory limit. Read directly,
# because the runner has no other settings.
MOST_SHOPS = int(os.environ.get("MOST_SHOPS") or 6)
MOST_LINE = 16_000_000  # bytes in one message
PATIENCE = 10.0  # seconds, for another server to answer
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


Percent = Annotated[int, Field(ge=0, le=100)]


class Look(BaseModel):
    """How a server is doing. No names of stores."""

    memory: Percent
    disk: Percent
    load: Annotated[int, Field(ge=0, le=100_000)]  # 100 means that every processor is busy
    open: Annotated[int, Field(ge=0, le=1_000)]
    most: Annotated[int, Field(ge=0, le=1_000)]
    version: Annotated[str, Field(max_length=200)]
    memory_mb: Annotated[int, Field(ge=1)]
    disk_mb: Annotated[int, Field(ge=1)]
    cpus: Annotated[int, Field(ge=1)]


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
        with suppress(OSError):
            self._writer.write(json.dumps(message).encode() + b"\n")
            await self._writer.drain()

    async def receive(self) -> dict[str, Any] | None:
        try:
            line = await self._reader.readline()
            answer: dict[str, Any] = (
                json.loads(line) if line else {"unavailable": "the runner stopped"}
            )
        except ValueError as problem:
            raise SandboxBroken("unreadable message") from problem
        except OSError as problem:  # the server is gone, and the store is not to blame
            raise SandboxUnavailable("the runner stopped") from problem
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
    controlling the whole server.

    `secrets` are for another server: the one it should have, and while that is changed, also the
    old one. Without any, the runner must be inside our own server.
    """

    def __init__(self, address: str, secrets: Sequence[str] = ()) -> None:
        self._host, _, port = address.rpartition(":")
        self._port = int(port)
        self._doors = [going_in(one) for one in secrets]

    async def _connect(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        try:
            if not self._doors:
                return await asyncio.open_connection(self._host, self._port, limit=2 * MOST_LINE)
            async with asyncio.timeout(PATIENCE):
                reader, writer = await self._through_the_door()
            keep_awake(writer.get_extra_info("socket"))
            return reader, writer
        except OSError as problem:  # also if it takes too long
            raise SandboxUnavailable("the sandbox runner does not answer") from problem

    async def _through_the_door(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        *others, last = self._doors
        for door in others:
            # Refused at the door. One that is not there at all fails with the last one, too.
            with suppress(OSError):
                return await asyncio.open_connection(
                    self._host, self._port, limit=2 * MOST_LINE, ssl=door
                )
        return await asyncio.open_connection(self._host, self._port, limit=2 * MOST_LINE, ssl=last)

    async def look(self) -> Look:
        """How that server is doing. It starts nothing there."""
        reader, writer = await self._connect()
        try:
            async with asyncio.timeout(PATIENCE):
                writer.write(json.dumps({"ask": "look"}).encode() + b"\n")
                await writer.drain()
                answer = json.loads(await reader.readline())
            return Look.model_validate(answer["look"])
        except (OSError, ValueError, KeyError, TypeError, ValidationError) as problem:
            raise SandboxUnavailable("the server did not say how it is") from problem
        finally:
            writer.close()

    @asynccontextmanager
    async def open(self, program: Program) -> AsyncIterator[Box]:
        reader, writer = await self._connect()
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


def other_server(settings: Settings, server_id: object, address: str | None) -> RemoteSandbox:
    """The door of another server. Raises SandboxUnavailable if our settings do not open it."""
    if not address:
        raise SandboxUnavailable("the server has no address")
    try:
        secrets = secrets_of(settings.hosting_secret.get_secret_value(), str(server_id))
        return RemoteSandbox(address, secrets)
    except (DoorClosed, ValueError) as problem:
        raise SandboxUnavailable(str(problem)) from problem
