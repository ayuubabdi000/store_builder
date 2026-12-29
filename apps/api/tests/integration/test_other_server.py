"""The door to another server: only who knows the secret gets in, on both sides (010, FR-918,
FR-933, NFR-903). Everything runs on this computer."""

import asyncio
import json
import socket
import ssl
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest

from store_builder.sandbox import runner as runner_program
from store_builder.sandbox.door import (
    DoorClosed,
    going_in,
    keep_awake,
    secret_of,
    secrets_of,
    standing_guard,
)
from store_builder.sandbox.provider import (
    MOST_LINE,
    Box,
    Program,
    RemoteSandbox,
    SandboxUnavailable,
)
from store_builder.sandbox.runner import Runner, listen, look_at

ROOT, NEW = "an-invented-root-secret-" + "a" * 20, "an-invented-new-secret-" + "b" * 20
SECRET = secret_of(ROOT, "server-1")


class Echo:
    """A sandbox that repeats what it hears."""

    def __init__(self) -> None:
        self.opened: list[Program] = []
        self.left = asyncio.Event()

    @asynccontextmanager
    async def open(self, program: Program) -> AsyncIterator[Box]:
        self.opened.append(program)
        said: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

        class One:
            async def send(self, message: Mapping[str, Any]) -> None:
                await said.put(dict(message))

            async def receive(self) -> dict[str, Any] | None:
                return await said.get()

        try:
            yield One()
        finally:
            self.left.set()


@asynccontextmanager
async def server(
    secret: str = SECRET, echo: Echo | None = None, shops: int = 3
) -> AsyncIterator[tuple[str, Echo]]:
    echo = echo or Echo()
    guard = Runner(echo, shops=shops, programs=("shop",), version="abc123")
    listening = await listen(guard, secret, "127.0.0.1", 0)
    try:
        yield f"127.0.0.1:{listening.sockets[0].getsockname()[1]}", echo
    finally:
        listening.close()


async def talk(sandbox: RemoteSandbox, program: Program = "shop") -> Any:
    async with asyncio.timeout(20), sandbox.open(program) as box:
        await box.send({"hello": "there"})
        return await box.receive()


async def test_who_knows_the_secret_gets_in() -> None:
    async with server() as (address, echo):
        assert await talk(RemoteSandbox(address, [SECRET])) == {"hello": "there"}
        assert echo.opened == ["shop"]
        async with asyncio.timeout(5):
            await echo.left.wait()  # leaving removes the store there


async def test_a_side_that_loses_its_power_is_noticed() -> None:
    """Without a word from it. So a store never stays open for a server that is gone."""
    with socket.create_server(("127.0.0.1", 0)) as there:
        ours = socket.create_connection(there.getsockname())
    with ours:
        keep_awake(ours)
        assert ours.getsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE)
        assert ours.getsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE) == 30


async def test_a_large_message() -> None:
    """The files of a whole store, there and back."""
    big = {"files": "x" * (MOST_LINE - 1_000)}
    async with server() as (address, _):
        async with asyncio.timeout(30), RemoteSandbox(address, [SECRET]).open("shop") as box:
            await box.send(big)
            assert await box.receive() == big


@pytest.mark.parametrize(
    "wrong", [secret_of(ROOT, "server-2"), secret_of(NEW, "server-1"), SECRET.upper(), "x" * 64]
)
async def test_a_wrong_secret(wrong: str) -> None:
    async with server() as (address, echo):
        with pytest.raises(SandboxUnavailable):
            await talk(RemoteSandbox(address, [wrong]))
        assert echo.opened == []
        assert await talk(RemoteSandbox(address, [SECRET])) == {"hello": "there"}


async def raw(address: str, context: ssl.SSLContext | None) -> bytes:
    """What somebody without our program gets."""
    host, _, port = address.rpartition(":")
    try:
        async with asyncio.timeout(10):
            reader, writer = await asyncio.open_connection(host, int(port), ssl=context)
            writer.write(b'{"program": "shop"}\n{"hello": "there"}\n')
            await writer.drain()
            return await reader.read(1000)
    except OSError:
        return b""


async def test_no_secret_at_all() -> None:
    anybody = ssl.create_default_context()
    anybody.check_hostname, anybody.verify_mode = False, ssl.CERT_NONE
    async with server() as (address, echo):
        for context in (None, anybody):
            assert b"there" not in await raw(address, context)
        with pytest.raises(SandboxUnavailable):
            await talk(RemoteSandbox(address))  # as inside the main server
        assert echo.opened == []


async def test_a_false_server_learns_nothing() -> None:
    """Somebody else answers at the address of our server."""
    heard: list[bytes] = []

    async def listen_only(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        heard.append(await reader.read(10_000))
        writer.close()

    plain = await asyncio.start_server(listen_only, "127.0.0.1", 0)
    other = standing_guard(secret_of("a-secret-of-somebody-else-" + "z" * 20, "server-1"))
    false = await asyncio.start_server(listen_only, "127.0.0.1", 0, ssl=other)
    async with plain, false:
        for one in (plain, false):
            address = f"127.0.0.1:{one.sockets[0].getsockname()[1]}"
            with pytest.raises(SandboxUnavailable):
                await talk(RemoteSandbox(address, [SECRET]))
        await asyncio.sleep(0.05)
    assert not any(b"hello" in one or b"program" in one for one in heard)


def test_nothing_weaker_is_offered() -> None:
    for context in (going_in(SECRET), standing_guard(SECRET)):
        # Python always lists the ones of TLS 1.3 too, and that version is switched off here.
        names = {one["name"] for one in context.get_ciphers() if one["protocol"] != "TLSv1.3"}
        assert names == {"ECDHE-PSK-CHACHA20-POLY1305"}
        assert context.minimum_version == context.maximum_version == ssl.TLSVersion.TLSv1_2


async def test_while_the_secret_is_changed() -> None:
    """The main server knows both. One server has the new one already, and the other not yet."""
    both = secrets_of(f"{NEW},{ROOT}", "server-1")
    assert both == [secret_of(NEW, "server-1"), SECRET]
    async with server(both[0]) as (changed, _), server(both[1]) as (waiting, _):
        for address in (changed, waiting):
            assert await talk(RemoteSandbox(address, both)) == {"hello": "there"}
        # Afterwards the old one opens nothing any more.
        with pytest.raises(SandboxUnavailable):
            await talk(RemoteSandbox(changed, [SECRET]))


def test_each_server_has_a_secret_of_its_own() -> None:
    names = [secret_of(ROOT, f"server-{number}") for number in range(20)]
    assert len(set(names)) == 20 and all(len(one) == 64 and ROOT not in one for one in names)
    assert secret_of(ROOT, "server-1") == SECRET


@pytest.mark.parametrize("weak", ["", "short", "x" * 31])
def test_a_weak_secret_opens_no_door(weak: str) -> None:
    for make in (going_in, standing_guard):
        with pytest.raises(DoorClosed):
            make(weak)
    with pytest.raises(DoorClosed):
        secret_of(weak, "server-1")


@pytest.mark.parametrize("weak", ["", "short"])
async def test_the_program_does_not_start_with_a_weak_secret(
    weak: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It must never fall back to the door without a secret, which is only for the main server."""
    monkeypatch.setenv("SANDBOX_IMAGE", "invented:1")
    monkeypatch.setenv("SANDBOX_RUNTIME", "runsc")
    monkeypatch.setenv("RUNNER_SECRET", weak)

    async def never(*_: Any, **__: Any) -> None:
        raise AssertionError("it listens")

    monkeypatch.setattr(asyncio, "start_server", never)
    with pytest.raises(SystemExit, match="RUNNER_SECRET"):
        await runner_program.main()


@pytest.mark.parametrize("program", ["check", "preview"])
async def test_only_published_stores_run_there(program: Program) -> None:
    async with server() as (address, echo):
        with pytest.raises(SandboxUnavailable):
            await talk(RemoteSandbox(address, [SECRET]), program)
        assert echo.opened == []


async def test_only_so_many_there() -> None:
    async with server(shops=1) as (address, _):
        door = RemoteSandbox(address, [SECRET])
        async with door.open("shop") as box:
            await box.send({"hello": 1})
            assert await box.receive() == {"hello": 1}
            with pytest.raises(SandboxUnavailable, match="too many"):
                await talk(door)


def numbers(folder: Path, free: int = 6_000_000, load: str = "0.50") -> Path:
    (folder / "meminfo").write_text(
        f"MemTotal:  8000000 kB\nMemFree:  100 kB\nMemAvailable:  {free} kB\n", encoding="ascii"
    )
    (folder / "loadavg").write_text(f"{load} 0.40 0.30 1/200 999\n", encoding="ascii")
    return folder


def test_the_numbers_of_a_server(tmp_path: Path) -> None:
    seen = look_at(numbers(tmp_path), tmp_path)
    assert (seen["memory"], seen["memory_mb"]) == (25, 7_812)
    assert 0 <= seen["disk"] <= 100 and seen["disk_mb"] > 0 and seen["cpus"] >= 1
    assert seen["load"] == round(50 / seen["cpus"])
    # Rounded up, so that 80.1 percent is above 80.
    assert look_at(numbers(tmp_path, free=1_599_000), tmp_path)["memory"] == 81


async def test_looking_at_another_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner_program, "PROC", numbers(tmp_path))
    async with server() as (address, echo):
        door = RemoteSandbox(address, [SECRET])
        async with door.open("shop") as box:
            await box.send({"hello": 1})
            await box.receive()
            seen = await door.look()
        assert (seen.memory, seen.open, seen.most, seen.version) == (25, 1, 3, "abc123")
        assert echo.opened == ["shop"]  # looking starts nothing
        with pytest.raises(SandboxUnavailable):
            await RemoteSandbox(address, ["x" * 64]).look()


async def test_a_server_that_says_nonsense() -> None:
    answers = [b"", b"no json\n", b"[]\n", b'{"look": 5}\n', b'{"look": {"memory": 500}}\n']

    async def nonsense(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readline()
        writer.write(answers.pop(0))
        await writer.drain()
        writer.close()

    listening = await asyncio.start_server(nonsense, "127.0.0.1", 0, ssl=standing_guard(SECRET))
    async with listening:
        address = f"127.0.0.1:{listening.sockets[0].getsockname()[1]}"
        while answers:
            with pytest.raises(SandboxUnavailable):
                await RemoteSandbox(address, [SECRET]).look()


async def test_a_server_that_is_silent(monkeypatch: pytest.MonkeyPatch) -> None:
    from store_builder.sandbox import provider

    monkeypatch.setattr(provider, "PATIENCE", 0.3)

    async def silent(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        with_nothing = await reader.read()
        assert with_nothing is not None
        writer.close()

    listening = await asyncio.start_server(silent, "127.0.0.1", 0)  # not even a greeting
    async with listening:
        address = f"127.0.0.1:{listening.sockets[0].getsockname()[1]}"
        door = RemoteSandbox(address, [SECRET])
        async with asyncio.timeout(5):
            with pytest.raises(SandboxUnavailable):
                await door.look()
            with pytest.raises(SandboxUnavailable):
                await talk(door)


async def test_the_answer_names_no_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner_program, "PROC", numbers(tmp_path))
    async with server() as (address, _):
        seen = await RemoteSandbox(address, [SECRET]).look()
    known = {"memory", "disk", "load", "open", "most", "version", "memory_mb", "disk_mb", "cpus"}
    assert set(json.loads(seen.model_dump_json())) == known
