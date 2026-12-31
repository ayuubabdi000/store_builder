"""What is wrong on the server, in one answer (FR-315, FR-317, FR-318)."""

import asyncio
import os
import time
from collections import namedtuple
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.core.database import MailData, SignData
from store_builder.deployments.gateway import create_shops
from store_builder.health import status
from store_builder.health.outside import Outside
from store_builder.health.signs import keep_signs
from store_builder.health.status import PARTS, in_words
from store_builder.marketplace.base import SearchRefused, SearchUnavailable
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.previews.gateway import create_gateway
from tests.fakes.sandbox import FakeSandboxes
from tests.filled import new_owner
from tests.shop import API

KEY = "a-long-key-of-the-watcher"
ALL = ("worker", "shops", "previews")


@pytest.fixture
def server(app: FastAPI, client: TestClient, tmp_path: Path, monkeypatch: Any) -> TestClient:
    """Everything is well."""
    sign = tmp_path / "backup"
    sign.write_text("")
    settings = app.state.settings
    settings.deployment_provider = "server"
    settings.watch_key = SecretStr(KEY)
    settings.backup_sign = str(sign)
    monkeypatch.setattr(status, "KEPT", 0)
    for name in ALL:
        leave(app, client, name)
    return client


def data(app: FastAPI) -> SignData:
    return SignData(app.state.mongo[app.state.settings.mongodb_database])


def leave(app: FastAPI, client: TestClient, name: str, age: int = 0, *trouble: str) -> None:
    assert client.portal
    at = datetime.now(UTC) - timedelta(seconds=age)
    client.portal.call(data(app).leave, name, at, list(trouble))


def parts(server: TestClient) -> list[str]:
    answer = server.get("/status", headers={"X-Watch-Key": KEY})
    body = answer.json()
    assert (answer.status_code, body["status"]) in ((200, "ok"), (503, "trouble"))
    assert answer.headers["cache-control"] == "no-store"
    return body["parts"]


def test_all_is_well(server: TestClient) -> None:
    assert parts(server) == []
    assert server.get("/status").json() == {"status": "ok"}


@pytest.mark.parametrize("name", ALL)
def test_a_program_stops(server: TestClient, app: FastAPI, name: str) -> None:
    leave(app, server, name, 100)
    assert parts(server) == []
    leave(app, server, name, 130)
    assert parts(server) == [name]
    for headers in ({}, {"X-Watch-Key": "wrong"}, {"X-Watch-Key": ""}):
        answer = server.get("/status", headers=headers)  # strangers learn only that much
        assert answer.status_code == 503 and answer.json() == {"status": "trouble"}


def test_a_program_that_never_began(server: TestClient, app: FastAPI) -> None:
    async def clear() -> None:
        await app.state.mongo[app.state.settings.mongodb_database]["signs"].delete_many({})

    assert server.portal
    server.portal.call(clear)
    assert parts(server) == list(ALL)
    app.state.settings.deployment_provider = "off"
    assert "shops" not in parts(server)  # not used on this server


def test_the_database(server: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def gone(_: Any) -> bool:
        raise ConnectionError("mongodb://secret@place")

    monkeypatch.setattr(status, "is_ready", gone)
    assert parts(server) == ["database"]


def test_the_backup(server: TestClient, app: FastAPI) -> None:
    sign = Path(app.state.settings.backup_sign)
    for hours, wrong in ((25, []), (27, ["backup"])):
        old = time.time() - hours * 3600
        os.utime(sign, (old, old))
        assert parts(server) == wrong
    sign.unlink()
    assert parts(server) == ["backup"]
    app.state.settings.backup_sign = ""  # a developer's computer
    assert parts(server) == []


def test_the_space(server: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    usage = namedtuple("usage", "total used free")
    for free, wrong in ((20, []), (14, ["space"])):
        monkeypatch.setattr("shutil.disk_usage", lambda _, f=free: usage(100, 100 - f, f))
        assert parts(server) == wrong


def test_outside_services_and_stores(server: TestClient, app: FastAPI) -> None:
    leave(app, server, "worker", 0, "text", "mail")
    leave(app, server, "shops", 0, "stores")
    assert parts(server) == ["text", "mail", "stores"]
    leave(app, server, "worker", 500, "text")
    assert "worker" in parts(server) and "text" not in parts(server)  # nobody knows now


def test_many_questions_are_one_look(
    server: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(status, "KEPT", 30)
    assert parts(server) == []
    leave(app, server, "worker", 999)
    assert parts(server) == []


def test_every_part_is_explained() -> None:
    text = in_words(list(PARTS))
    for name, (what, first) in PARTS.items():
        assert what in text and first in text and name
    assert in_words([]) == "Everything runs."


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 26, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def go(self, minutes: float) -> None:
        self.now += timedelta(minutes=minutes)


class Service:
    name = "service"

    def __init__(self) -> None:
        self.problem: Exception | None = None

    async def ask(self, word: str) -> str:
        if self.problem:
            raise self.problem
        return word


async def test_a_service_that_keeps_failing() -> None:
    clock, service = Clock(), Service()
    outside = Outside(clock)
    watched = outside.watch("text", service)
    assert watched.name == "service" and await watched.ask("hello") == "hello"

    async def fail(problem: Exception, times: int, minutes: float) -> None:
        service.problem = problem
        for _ in range(times):
            clock.go(minutes)
            with pytest.raises(type(problem)):
                await watched.ask("secret words")

    await fail(ModelUnavailable("busy"), 20, 0.1)
    assert outside.trouble() == []  # a short storm
    await fail(ModelUnavailable("busy"), 2, 6)
    assert outside.trouble() == ["text"]
    service.problem = None
    await watched.ask("hello")
    assert outside.trouble() == []
    await fail(SearchUnavailable("x"), 4, 10)
    assert outside.trouble() == []  # too few to be sure
    await fail(ModelRefused("model_access"), 1, 1)
    assert outside.trouble() == ["text"]
    # It answers, but does not like what it was asked.
    await fail(ModelRefused("model_refused"), 1, 1)
    assert outside.trouble() == []
    await fail(SearchRefused("search_credits"), 6, 5)
    assert outside.trouble() == ["text"]
    clock.go(25 * 60)
    assert outside.trouble() == []  # nobody has asked for a day


async def test_a_mistake_of_our_own_is_not_the_service() -> None:
    clock, service = Clock(), Service()
    outside = Outside(clock)
    service.problem = KeyError("ours")
    for _ in range(9):
        clock.go(5)
        with pytest.raises(KeyError):
            await outside.watch("text", service).ask("x")
    assert outside.trouble() == []


def test_programs_leave_signs(app: FastAPI, client: TestClient) -> None:
    async def names() -> set[str]:
        found = await data(app).read()
        return {name for name, at, _ in found if datetime.now(UTC) - at < timedelta(minutes=1)}

    def wait_for(name: str) -> None:
        assert client.portal
        for _ in range(200):
            if name in client.portal.call(names):
                return
            time.sleep(0.02)
        raise AssertionError(f"no sign of {name}")

    settings = app.state.settings
    with TestClient(create_shops(settings, FakeSandboxes(), pause=0.02)):
        wait_for("shops")
    with TestClient(create_gateway(settings, FakeSandboxes())):
        wait_for("previews")

    async def worker() -> None:
        signs = asyncio.create_task(keep_signs(data(app), "worker", lambda: ["text"], 0.01))
        await asyncio.sleep(0.2)
        signs.cancel()
        await asyncio.wait({signs})

    assert client.portal
    client.portal.call(worker)
    wait_for("worker")


def test_shops_that_cannot_look_leave_no_sign(
    app: FastAPI, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(_: Any) -> Any:
        raise ConnectionError("no database")

    monkeypatch.setattr("store_builder.core.database.HostedData.wanted", broken)
    with TestClient(create_shops(app.state.settings, FakeSandboxes(), pause=0.01)):
        time.sleep(0.3)
    assert client.portal
    assert client.portal.call(data(app).read) == []


def test_a_store_that_stays_closed(
    app: FastAPI, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The programs run, but a published store cannot be opened."""
    new_owner(app, client, "amina@example.com").add_store("Honey")  # it has no files to start
    monkeypatch.setattr("store_builder.deployments.gateway.LONGEST_CLOSED", 0.1)
    monkeypatch.setattr("store_builder.deployments.gateway.SIGN", 0.01)

    async def trouble() -> list[str]:
        return [one for _, _, found in await data(app).read() for one in found]

    with TestClient(create_shops(app.state.settings, FakeSandboxes(), pause=0.02)):
        assert client.portal
        for _ in range(200):
            if client.portal.call(trouble) == ["stores"]:
                return
            time.sleep(0.02)
    raise AssertionError("nobody noticed")


def test_owners_are_told(server: TestClient, app: FastAPI) -> None:
    assert server.get(f"{API}/notes").status_code == 401
    owner = new_owner(app, server, "amina@example.com")
    assert owner.client.get(f"{API}/notes").json() == {
        "trouble": [],
        "address_silent": False,
        "near": [],
        "plan": None,
        "credits": None,
        "dearer": None,
        "credits_from": None,
        "suppliers": [],
    }
    leave(app, server, "worker", 0, "text", "mail")
    leave(app, server, "shops", 0, "stores")
    # Only what matters for their work.
    assert owner.client.get(f"{API}/notes").json()["trouble"] == ["text", "mail"]
    leave(app, server, "worker", 500, "text")
    assert owner.client.get(f"{API}/notes").json()["trouble"] == ["worker"]


def test_credits_that_do_not_add_up(server: TestClient, app: FastAPI) -> None:
    """The worker looks once an hour, so its sign counts until it says something else."""
    assert server.portal
    old = datetime.now(UTC) - timedelta(hours=1)
    for trouble in (["credits"], []):
        server.portal.call(data(app).leave, "credits", old, trouble)
        assert parts(server) == trouble


def test_a_wrong_setting_for_emails(server: TestClient, app: FastAPI) -> None:
    now = datetime.now(UTC)
    mail = MailData(app.state.mongo[app.state.settings.mongodb_database])
    assert server.portal

    async def refused() -> None:
        await mail.pause(now, now, wrong=True)

    server.portal.call(refused)
    assert parts(server) == []  # without a service it does not matter
    app.state.settings.mail_provider = "lettr"
    assert parts(server) == ["mail_setting"]
    server.portal.call(mail.works)
    assert parts(server) == []


def test_servers_and_orders(server: TestClient, app: FastAPI) -> None:
    """010, FR-922, FR-924. Each one alone, and nothing for what is over."""
    assert server.portal
    db = app.state.mongo[app.state.settings.mongodb_database]
    now = datetime.now(UTC)
    one = {"_id": uuid4(), "state": "ready", "most": 2, "used": 0, "created_at": now}
    order = {"_id": uuid4(), "kind": "buy", "open": "buy", "state": "unclear", "item_id": "kvm2"}
    order |= {"price": 1, "needed": 1, "hostname": "sb-invented", "tries": 1}
    order |= {"created_at": now, "updated_at": now}

    async def put(name: str, record: dict[str, Any]) -> None:
        await db[name].replace_one({"_id": record["_id"]}, record, upsert=True)

    server.portal.call(put, "servers", one)
    assert parts(server) == []
    server.portal.call(put, "servers", {**one, "trouble": "memory"})
    assert parts(server) == []  # it only gets no new stores
    server.portal.call(put, "servers", {**one, "trouble": "silent"})
    assert parts(server) == ["servers"]
    server.portal.call(put, "servers", {**one, "state": "ended", "trouble": "silent"})
    assert parts(server) == []
    server.portal.call(put, "server_orders", order)
    assert parts(server) == ["orders"]
    server.portal.call(put, "server_orders", {**order, "state": "needs_owner"})
    assert parts(server) == ["orders"]
    order.pop("open")
    server.portal.call(put, "server_orders", {**order, "state": "ended"})
    assert parts(server) == []
    leave(app, server, "renewals", 60 * 60, "renewals")
    assert parts(server) == []  # an old sign, and nothing is bought any more
    app.state.settings.hosting_provider = "pretend"
    assert parts(server) == ["renewals"]


def test_the_watcher_knows_every_part() -> None:
    """Otherwise an alarm only says that something is wrong."""
    text = (Path(__file__).parents[4] / "infra/watch/watch.py").read_text(encoding="utf-8")
    listed = text.partition("KNOWN = {")[2].partition("}")[0]
    assert [name for name in PARTS if f'"{name}"' not in listed] == []
