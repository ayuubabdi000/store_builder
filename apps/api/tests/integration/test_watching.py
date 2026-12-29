"""Every server is looked at, so that a full or silent one is noticed (010, FR-905, FR-906)."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr

from store_builder.core.config import Settings
from store_builder.core.database import Database, NoRoom, PlaceData, ServerData
from store_builder.hosting.watching import Watcher, keep_watching, way_in
from store_builder.sandbox import runner as runner_program
from store_builder.sandbox.door import secret_of
from store_builder.sandbox.provider import Look, RemoteSandbox, SandboxUnavailable
from store_builder.sandbox.runner import Runner, listen
from tests.integration.test_other_server import Echo
from tests.integration.test_places import add

NOW = datetime(2027, 1, 1, tzinfo=UTC)
ROOT = "an-invented-root-secret-" + "a" * 20
WELL = {"memory": 41, "disk": 23, "load": 12, "open": 3, "most": 7, "version": "abc"}
WELL |= {"memory_mb": 7940, "disk_mb": 98304, "cpus": 2}


class Servers:
    """What each server says. One that is not in here does not answer."""

    def __init__(self) -> None:
        self.says: dict[Any, dict[str, Any]] = {"main": WELL}
        self.asked: list[Any] = []

    def way(self, server: Any) -> Any:
        says, asked, name = self.says, self.asked, server["_id"]

        class One:
            async def look(self) -> Look:
                asked.append(name)
                if name not in says:
                    raise SandboxUnavailable("nobody there")
                return Look.model_validate(says[name])

        return One()


@pytest.fixture
def servers() -> Servers:
    return Servers()


def watcher(db: Database, servers: Servers, since: datetime = NOW) -> Watcher:
    return Watcher(ServerData(db), PlaceData(db), servers.way, most=3, since=since)


async def one(db: Database, name: Any) -> dict[str, Any]:
    found = await db["servers"].find_one({"_id": name})
    assert found
    return found


async def test_what_a_server_says_is_kept(app_db: Database, servers: Servers) -> None:
    second = await add(app_db)
    await app_db["server_looks"].delete_many({})
    servers.says[second] = {**WELL, "memory": 55}
    await watcher(app_db, servers).look(NOW)
    main = await one(app_db, "main")  # known before the first store is published
    assert (main["most"], main["used"], main["seen_at"]) == (3, 0, NOW)
    assert (main["memory_mb"], main["disk_mb"], main["cpus"]) == (7940, 98304, 2)
    assert "memory_mb" not in await one(app_db, second)  # there it is what was bought
    looks = {look["server_id"]: look for look in await app_db["server_looks"].find().to_list()}
    assert looks[second]["memory"] == 55 and looks["main"]["open"] == 3
    assert looks[second]["at"] == NOW
    assert looks[second]["delete_at"] == NOW + timedelta(days=30)


@pytest.mark.parametrize("what", ["memory", "disk"])
async def test_a_full_server_is_noticed_and_gets_nothing_new(
    app_db: Database, servers: Servers, what: str
) -> None:
    watching, places = watcher(app_db, servers), PlaceData(app_db)
    servers.says["main"] = {**WELL, what: 81}
    await watching.look(NOW)
    assert (await one(app_db, "main"))["trouble"] == what
    with pytest.raises(NoRoom):
        await places.keep(uuid4(), NOW)
    servers.says["main"] = {**WELL, what: 80}
    await watching.look(NOW + timedelta(minutes=1))
    assert "trouble" not in await one(app_db, "main")
    assert await places.keep(uuid4(), NOW + timedelta(minutes=1)) == "main"


async def test_a_silent_server_is_noticed_after_five_minutes(
    app_db: Database, servers: Servers
) -> None:
    second = await add(app_db)
    servers.says[second] = WELL
    watching = watcher(app_db, servers)
    await watching.look(NOW)
    del servers.says[second], servers.says["main"]
    await watching.look(NOW + timedelta(minutes=5))  # a short break is no trouble
    for name in (second, "main"):
        assert "trouble" not in await one(app_db, name)
    late = NOW + timedelta(minutes=5, seconds=1)
    await watching.look(late)
    for name in (second, "main"):
        found = await one(app_db, name)
        assert (found["trouble"], found["seen_at"], found["state"]) == ("silent", NOW, "ready")
    with pytest.raises(NoRoom):
        await PlaceData(app_db).keep(uuid4(), late)
    assert await app_db["server_looks"].count_documents({"at": late}) == 0
    servers.says[second] = WELL
    await watching.look(late + timedelta(minutes=1))
    assert "trouble" not in await one(app_db, second)
    assert await PlaceData(app_db).keep(uuid4(), late + timedelta(minutes=1)) == second


async def test_a_break_of_our_own_does_not_count(app_db: Database, servers: Servers) -> None:
    """We were away for a day. That says nothing about the servers."""
    second = await add(app_db)
    back = NOW + timedelta(days=1)
    watching = watcher(app_db, servers, since=back)
    await watching.look(back)
    assert "trouble" not in await one(app_db, second)
    for _ in range(3):
        assert await PlaceData(app_db).keep(uuid4(), back) == "main"
    with pytest.raises(NoRoom):  # nothing goes to the other one before it has answered
        await PlaceData(app_db).keep(uuid4(), back)
    await watching.look(back + timedelta(minutes=6))
    assert (await one(app_db, second))["trouble"] == "silent"


async def test_only_servers_that_are_there_are_asked(app_db: Database, servers: Servers) -> None:
    states = ["setting_up", "testing", "ready", "draining", "lost", "broken", "ended"]
    names = {state: await add(app_db, state=state) for state in states}
    servers.says |= dict.fromkeys(names.values(), WELL)
    await watcher(app_db, servers).look(NOW)
    there = {names[state] for state in ("testing", "ready", "draining", "lost")}
    assert set(servers.asked) == {"main", *there}
    for state, name in names.items():
        # Looking decides nothing, except that one that was lost and answers is back.
        assert (await one(app_db, name))["state"] == ("ready" if state == "lost" else state)


async def test_one_that_breaks_does_not_stop_the_others(app_db: Database, servers: Servers) -> None:
    bad, slow, good = [await add(app_db) for _ in range(3)]
    servers.says[good] = {**WELL, "memory": 90}

    class Slow:
        async def look(self) -> Look:
            await asyncio.sleep(60)
            raise AssertionError

    def broken(server: Any) -> Any:
        if server["_id"] == bad:
            raise RuntimeError("an unexpected error")
        return Slow() if server["_id"] == slow else servers.way(server)

    async with asyncio.timeout(5):
        await Watcher(
            ServerData(app_db), PlaceData(app_db), broken, most=3, since=NOW, patience=0.2
        ).look(NOW)
    assert (await one(app_db, good))["trouble"] == "memory"


async def test_a_server_that_ended_meanwhile_stays_as_it_is(app_db: Database) -> None:
    gone = await add(app_db, state="ended")
    data = ServerData(app_db)
    await data.saw(gone, WELL, "memory", NOW + timedelta(minutes=1))
    await data.silent(gone)
    found = await one(app_db, gone)
    assert found["seen_at"] == NOW and "trouble" not in found


async def test_it_goes_on_after_an_error(app_db: Database, servers: Servers) -> None:
    watching, done = watcher(app_db, servers), asyncio.Event()
    calls = 0

    async def look(now: datetime) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("the database is away")
        done.set()

    watching.look = look  # type: ignore[method-assign]
    task = asyncio.create_task(keep_watching(watching, pause=0.01))
    async with asyncio.timeout(5):
        await done.wait()
    task.cancel()


async def test_through_the_real_door(
    app_db: Database, app_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    numbers = {name: WELL[name] for name in ("memory", "disk", "load", "memory_mb")}
    numbers |= {"disk_mb": 98304, "cpus": 2}
    monkeypatch.setattr(runner_program, "look_at", lambda proc, disk: numbers)
    second = await add(app_db)
    guard = Runner(Echo(), shops=3, programs=("shop",), version="abc")
    server = await listen(guard, secret_of(ROOT, str(second)), "127.0.0.1", 0)
    address = f"127.0.0.1:{server.sockets[0].getsockname()[1]}"
    await app_db["servers"].update_one({"_id": second}, {"$set": {"address": address}})
    later = NOW + timedelta(minutes=3)
    try:
        watching = Watcher(
            ServerData(app_db), PlaceData(app_db), way_in(app_settings), most=3, since=NOW
        )
        await watching.look(later)
    finally:
        server.close()
    assert (await one(app_db, second))["seen_at"] == later
    assert "seen_at" not in await one(app_db, "main")  # without a Runner nobody can be asked


@pytest.fixture
def app_settings() -> Settings:
    """Without reading any file with settings."""
    return Settings.model_construct(
        sandbox_provider="docker", sandbox_runner="127.0.0.1:1", hosting_secret=SecretStr(ROOT)
    )


def test_the_way_to_each_server(app_settings: Settings) -> None:
    way, name = way_in(app_settings), UUID(int=1)
    assert way({"_id": "main"}) is None
    with_runner = way_in(app_settings.model_copy(update={"sandbox_provider": "runner"}))
    assert isinstance(with_runner({"_id": "main"}), RemoteSandbox)
    assert isinstance(way({"_id": name, "address": "127.0.0.1:2"}), RemoteSandbox)
    with pytest.raises(SandboxUnavailable):
        way({"_id": name})  # no address
    for wrong in ("", "short"):
        poor = app_settings.model_copy(update={"hosting_secret": SecretStr(wrong)})
        with pytest.raises(SandboxUnavailable):
            way_in(poor)({"_id": name, "address": "127.0.0.1:2"})


def test_the_worker_looks() -> None:
    worker = Path(runner_program.__file__).parents[1] / "jobs" / "worker.py"
    assert "keep_watching(" in worker.read_text(encoding="utf-8")
