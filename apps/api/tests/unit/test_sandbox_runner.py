"""What the sandbox runner passes on, and what it refuses."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest

from store_builder.sandbox.provider import (
    DockerSandbox,
    Program,
    RemoteSandbox,
    SandboxBroken,
    SandboxUnavailable,
)
from store_builder.sandbox.runner import Runner
from tests.fakes.sandbox import FakeSandboxes


@asynccontextmanager
async def running(sandboxes: Any, most: int = 4) -> AsyncIterator[RemoteSandbox]:
    server = await asyncio.start_server(Runner(sandboxes, most, shops=1).serve, "127.0.0.1", 0)
    async with server:
        yield RemoteSandbox(f"127.0.0.1:{server.sockets[0].getsockname()[1]}")


async def test_messages_go_both_ways() -> None:
    # The second one pretends to come from the runner itself.
    sandboxes = FakeSandboxes({"ok": True}, {"unavailable": "a lie"})
    async with running(sandboxes) as remote, remote.open("check") as box:
        assert await box.receive() == {"ok": True}
        assert await box.receive() == {"unavailable": "a lie"}
        assert await box.receive() is None
    assert sandboxes.open_now == 0


@pytest.mark.parametrize(
    ("problem", "raised"),
    [
        (SandboxUnavailable("no image"), SandboxUnavailable),
        (SandboxBroken("nonsense"), SandboxBroken),
    ],
)
async def test_problems_are_passed_on(problem: Exception, raised: type[Exception]) -> None:
    async with running(FakeSandboxes(problem)) as remote, remote.open("check") as box:
        with pytest.raises(raised, match=str(problem)):
            await box.receive()


async def test_only_known_programs_and_only_so_many() -> None:
    class Waits(FakeSandboxes):
        async def receive(self) -> dict[str, Any] | None:
            await asyncio.Event().wait()
            return None

    sandboxes = Waits()
    async with running(sandboxes, most=1) as remote:
        other: Any = "sh"
        with pytest.raises(SandboxUnavailable):
            async with remote.open(other) as box:
                await box.receive()
        program: Program = "preview"
        async with remote.open(program):
            for _ in range(100):
                if sandboxes.open_now:
                    break
                await asyncio.sleep(0.01)
            with pytest.raises(SandboxUnavailable, match="too many"):
                async with remote.open(program) as box:
                    await box.receive()
            # Published stores have places of their own.
            async with remote.open("shop"):
                for _ in range(100):
                    if sandboxes.open_now == 2:
                        break
                    await asyncio.sleep(0.01)
                assert sandboxes.open_now == 2
        for _ in range(100):
            if not sandboxes.open_now:
                break
            await asyncio.sleep(0.01)
        assert sandboxes.open_now == 0  # leaving frees the place
        async with remote.open(program):
            pass


async def test_no_runner() -> None:
    with pytest.raises(SandboxUnavailable, match="does not answer"):
        async with RemoteSandbox("127.0.0.1:1").open("check"):
            pass


async def test_published_stores_give_way_to_the_rest_of_the_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commands: list[tuple[str, ...]] = []

    async def remember(*command: str, **_: Any) -> None:
        commands.append(command)
        raise OSError("not started")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", remember)
    with pytest.raises(SandboxUnavailable):
        async with DockerSandbox("image", "runsc").open("shop"):
            pass
    [command] = commands
    wanted = {"--memory=1g", "--memory-swap=1g", "--oom-score-adj=1000", "--cpu-shares=256"}
    assert wanted | {"--network=none", "--runtime=runsc"} <= set(command)
