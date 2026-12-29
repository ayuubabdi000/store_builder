"""A server that you bought by hand: added, tested with a real page, and only then used
(010, FR-914, FR-916, FR-926)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import base64
from collections.abc import AsyncIterator, Iterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from store_builder.core.database import Database, NoRoom, PlaceData, ServerData
from store_builder.hosting.adding import NAME, Adder, TestFailed, keep_adding, try_page
from store_builder.sandbox.door import secret_of
from store_builder.sandbox.provider import Look, SandboxBroken, SandboxUnavailable
from tests.filled import Owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_places import add, look
from tests.integration.test_watching import WELL

NOW = datetime(2027, 1, 1, tzinfo=UTC)
ROOT, NEW = "an-invented-root-secret-" + "a" * 20, "an-invented-new-secret-" + "b" * 20
BODY: dict[str, Any] = {"name": "Second", "address": "203.0.113.20", "memory_gb": 8}
FILES = {"package.json": b"{}"}


@pytest.fixture
def ready(app: FastAPI) -> Iterator[Any]:
    settings = app.state.settings
    settings.hosting_secret = SecretStr(ROOT)
    settings.hosting_address, settings.hosting_version = "203.0.113.7", "0a1b2c3"
    yield settings
    settings.hosting_secret = SecretStr("")
    settings.hosting_address = settings.hosting_version = ""


def post(inside: Owner, **changes: Any) -> Any:
    return inside.client.post(f"{OP}/servers", json={**BODY, **changes})


def test_adding_gives_the_script(ready: Any, inside: Owner) -> None:
    answer = post(inside)
    assert answer.status_code == 201, answer.text
    assert answer.headers["cache-control"] == "no-store"
    found = answer.json()
    assert (found["state"], found["places"]) == ("setting_up", 6)
    assert f"RUNNER_SECRET={secret_of(ROOT, found['id'])}\n" in found["script"]
    assert "from 203.0.113.7 to any port 8443" in found["script"]
    assert "MOST_SHOPS=6\n" in found["script"] and ":0a1b2c3" in found["script"]
    assert ROOT not in answer.text  # it would open every server


def test_adding_twice_is_the_same_server(ready: Any, inside: Owner) -> None:
    first, again = post(inside).json(), post(inside, memory_gb=4).json()
    assert first["id"] == again["id"] and again["places"] == 2


def test_the_new_secret_while_it_is_changed(ready: Any, inside: Owner) -> None:
    ready.hosting_secret = SecretStr(f"{NEW},{ROOT}")
    found = post(inside).json()
    assert secret_of(NEW, found["id"]) in found["script"]
    assert secret_of(ROOT, found["id"]) not in found["script"]


def test_your_limit_of_places_counts(ready: Any, inside: Owner) -> None:
    assert inside.client.put(f"{OP}/servers/limits", json={"most_places": 3}).status_code == 200
    assert post(inside).json()["places"] == 3


@pytest.mark.parametrize(
    "wrong",
    [
        {"address": "example.com"}, {"address": "127.0.0.1"}, {"address": "0.0.0.0"},  # noqa: S104
        {"address": "::1"}, {"address": "203.0.113.20; reboot"}, {"memory_gb": 2},
        {"memory_gb": 0}, {"name": ""}, {"more": 1},
    ],
)  # fmt: skip
def test_what_makes_no_sense(ready: Any, inside: Owner, wrong: dict[str, Any]) -> None:
    assert post(inside, **wrong).status_code == 422


def test_the_main_server_is_no_other_one(ready: Any, inside: Owner) -> None:
    assert code(post(inside, address="203.0.113.7")) == "main_server"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("hosting_secret", SecretStr("")), ("hosting_secret", SecretStr("short")),
        ("hosting_address", ""), ("hosting_address", "example.com"), ("hosting_version", ""),
        ("hosting_version", "a b"),
    ],
)  # fmt: skip
def test_without_a_setting_nothing_is_added(
    ready: Any, inside: Owner, name: str, value: Any
) -> None:
    setattr(ready, name, value)
    refused = post(inside)
    assert code(refused) == "hosting_settings_missing"
    assert name.upper() in refused.json()["error"]["next_action"]
    assert ROOT not in refused.text


def test_nobody_else(ready: Any, inside: Owner, owner: Owner) -> None:
    assert owner.client.post(f"{OP}/servers", json=BODY).status_code == 404


# What the worker does with it.


class Box:
    """A new server's sandbox. It asks for the products, as a real store does."""

    def __init__(self, server: "Server") -> None:
        self.server, self.said = server, asyncio.Queue[Any]()
        self.shown = ""

    async def send(self, message: Mapping[str, Any]) -> None:
        if "files" in message:
            self.server.files.append(message)
            await self.said.put(self.server.first)
        elif "page" in message:
            path = f"/storefront/v1/stores/{self.server.files[-1]['store']}/products"
            await self.said.put({"catalog": 5, "method": "GET", "path": path})
        else:
            assert message["status"] == 200
            self.shown = base64.b64decode(message["body"]).decode() + self.server.wrong
            text = "nothing" if self.server.wrong else self.shown
            body = base64.b64encode(text.encode()).decode()
            await self.said.put({"page": 1, "status": self.server.status, "body": body})

    async def receive(self) -> Any:
        said = await self.said.get()
        if isinstance(said, Exception):
            raise said
        return said


class Server:
    def __init__(self) -> None:
        self.first: Any = {"ready": True}
        self.status, self.wrong = 200, ""
        self.files: list[Any] = []
        self.says: Any = WELL

    async def look(self) -> Look:
        if self.says is None:
            raise SandboxUnavailable("nobody there")
        return Look.model_validate(self.says)

    @asynccontextmanager
    async def open(self, program: str) -> AsyncIterator[Any]:
        assert program == "shop"
        yield Box(self)


async def files() -> Mapping[str, bytes]:
    return FILES


async def new(db: Database) -> UUID:
    found = await ServerData(db).add("Second", "203.0.113.20:8443", 8192, 6, NOW)
    assert found
    name: UUID = found["_id"]
    return name


async def one(db: Database, name: Any) -> dict[str, Any]:
    found = await db["servers"].find_one({"_id": name})
    assert found
    return found


async def test_ready_only_after_its_page(app_db: Database) -> None:
    server, name = Server(), await new(app_db)
    adder = Adder(ServerData(app_db), lambda _: server, files)  # type: ignore[arg-type, return-value]
    places = PlaceData(app_db)
    server.says = None
    await adder.go_on()
    assert (await one(app_db, name))["state"] == "setting_up"  # its script still runs
    server.says = WELL
    await places.begin(0, NOW)  # no room on the main server

    async def later() -> Mapping[str, bytes]:
        """While it is tested, no store of an owner may come."""
        assert (await one(app_db, name))["state"] == "testing"
        await look(app_db, name)
        await app_db["servers"].update_one({"_id": name}, {"$set": {"seen_at": NOW}})
        with pytest.raises(NoRoom):
            await places.keep(uuid4(), NOW)
        return FILES

    await Adder(ServerData(app_db), lambda _: server, later).go_on()  # type: ignore[arg-type, return-value]
    found = await one(app_db, name)
    assert (found["state"], found["disk_mb"], found["cpus"]) == ("ready", 98304, 2)
    assert found["memory_mb"] == 8192  # what was bought
    assert await places.keep(uuid4(), NOW) == name
    await adder.go_on()
    assert len(server.files) == 1  # once is enough


@pytest.mark.parametrize(
    "bad",
    [
        {"first": {"problem": "build", "output": "no"}}, {"first": None}, {"status": 500},
        {"wrong": "x"}, {"first": SandboxBroken("nonsense")},
    ],
)  # fmt: skip
async def test_a_failed_test(app_db: Database, bad: dict[str, Any]) -> None:
    server, name = Server(), await new(app_db)
    for key, value in bad.items():
        setattr(server, key, value)
    adder = Adder(ServerData(app_db), lambda _: server, files)  # type: ignore[arg-type, return-value]
    await adder.go_on()
    found = await one(app_db, name)
    assert (found["state"], found["trouble"]) == ("broken", "test")
    await adder.go_on()
    assert len(server.files) == 1  # it waits for you
    assert await new(app_db) == name  # added again, it gets another chance
    found = await one(app_db, name)
    assert found["state"] == "setting_up" and "trouble" not in found


async def test_a_broken_connection_is_no_failed_test(app_db: Database) -> None:
    server, name = Server(), await new(app_db)
    server.first = SandboxUnavailable("the connection broke")
    adder = Adder(ServerData(app_db), lambda _: server, files)  # type: ignore[arg-type, return-value]
    await adder.go_on()
    assert (await one(app_db, name))["state"] == "testing"
    server.first = {"ready": True}
    await adder.go_on()
    assert (await one(app_db, name))["state"] == "ready"


async def test_a_server_smaller_than_it_was_said(app_db: Database) -> None:
    server, name = Server(), await new(app_db)
    server.says = {**WELL, "memory_mb": 3900}
    await Adder(ServerData(app_db), lambda _: server, files).go_on()  # type: ignore[arg-type, return-value]
    found = await one(app_db, name)
    assert (found["state"], found["trouble"]) == ("broken", "size") and not server.files


async def test_a_server_in_use_is_not_added_again(app_db: Database) -> None:
    name, data = await new(app_db), ServerData(app_db)
    for state in ("ready", "draining", "lost", "ended"):
        await app_db["servers"].update_one({"_id": name}, {"$set": {"state": state}})
        assert await data.add("Second", "203.0.113.20:8443", 8192, 6, NOW) is None
        await data.move(name, "broken", trouble="test")
        assert (await one(app_db, name))["state"] == state
    broken = {"$set": {"state": "broken", "used": 1}}  # a store has its place there
    await app_db["servers"].update_one({"_id": name}, broken)
    assert await data.add("Second", "203.0.113.20:8443", 8192, 6, NOW) is None


async def test_too_slow_is_a_failed_test() -> None:
    server = Server()
    server.first = {"something": "else"}
    with pytest.raises(TestFailed, match="too long"):
        await try_page(server, FILES, longest=0.1)  # type: ignore[arg-type]


async def test_no_data_of_an_owner_is_sent() -> None:
    server = Server()
    await try_page(server, FILES)  # type: ignore[arg-type]
    assert set(server.files[0]) == {"files", "store"} and "test" in server.files[0]["store"]
    assert NAME.startswith("Invented")


async def test_it_goes_on_after_an_error() -> None:
    calls, done = 0, asyncio.Event()

    class Bad:
        async def go_on(self) -> None:
            nonlocal calls
            calls += 1
            if calls > 1:
                done.set()
            raise RuntimeError("the database is away")

    task = asyncio.create_task(keep_adding(Bad(), pause=0.01))  # type: ignore[arg-type]
    async with asyncio.timeout(5):
        await done.wait()
    task.cancel()
