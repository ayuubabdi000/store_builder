"""Planted secrets must not turn up anywhere (NFR-005), and nobody reaches another store (NFR-002).

Every secret setting gets a value of its own. Then a store goes through everything, from the brief
to publishing, and all that leaves the program or is kept by it is searched for those values.
"""

import base64
import io
import logging
import time
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.app import create_app
from store_builder.core.config import Settings
from store_builder.core.database import STORE_COLLECTIONS
from store_builder.core.logging import HIDDEN, JsonFormatter, hide, redact
from store_builder.deployments.gateway import create_shops
from store_builder.models_gateway.coding import ModelReply, ModelRequest
from store_builder.models_gateway.stand_in import StandInModel
from store_builder.operator.proof import code_at, new_secret
from store_builder.sandbox.provider import DockerSandbox
from store_builder.sandbox.selftest import example_store, try_to_escape
from tests.conftest import ORIGIN
from tests.fakes.sandbox import FakeSandboxes, FakeStore, page
from tests.filled import OF_NOBODY, OF_PEOPLE
from tests.integration.test_deployments import publish
from tests.integration.test_images import Watched, make
from tests.integration.test_orders import Shopper
from tests.integration.test_orders import publish as publish_shop
from tests.integration.test_provisioning import build
from tests.integration.test_storefront_api import approve
from tests.letters import Mailbox
from tests.real import go_real, order_now, send
from tests.shop import API, BRIEF, Shop

SECRETS = [name for name, field in Settings.model_fields.items() if field.annotation is SecretStr]
PLANTED = {name: f"PLANTED-{name}-0a1b2c3d4e5f" for name in SECRETS if name != "mongodb_uri"}
COLLECTIONS = STORE_COLLECTIONS | OF_PEOPLE | OF_NOBODY
MARKS = ("PLANTED-", "sb_app:local-only", "sb_migrate:local-only")


class Listening(StandInModel):
    """Answers like the stand-in, and keeps every prompt."""

    def __init__(self) -> None:
        self.prompts: list[Any] = []
        self.broken = False

    async def generate(self, request: ModelRequest) -> ModelReply:
        self.prompts.append(request)
        if self.broken:
            raise RuntimeError(f"cannot connect with key {PLANTED['coding_model_token']}")
        return await super().generate(request)


@pytest.fixture
def planted(app: FastAPI, checkpoints: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[Shop]:
    for name, value in PLANTED.items():
        monkeypatch.setenv(name.upper(), value)
    monkeypatch.setenv("MONGODB_ADMIN_URI", "mongodb://sb_migrate:local-only@127.0.0.1/")
    secrets = {name: SecretStr(value) for name, value in PLANTED.items()}
    changed = create_app(app.state.settings.model_copy(update=secrets))
    # As when the program starts. Copied settings are not checked again.
    hide(*PLANTED.values())
    with TestClient(changed, headers={"Origin": ORIGIN}) as client:
        yield Shop(changed, client, checkpoints, "owner@example.com")


@pytest.fixture
def logs(planted: Shop) -> Iterator[io.StringIO]:
    """What the program writes, in the form that it uses."""
    written = io.StringIO()
    handler = logging.StreamHandler(written)
    handler.setFormatter(JsonFormatter())
    logging.getLogger().addHandler(handler)
    yield written
    logging.getLogger().removeHandler(handler)


def text_of(value: Any) -> str:
    """Everything inside, with the files of a store unpacked."""
    if isinstance(value, dict):
        return " ".join(f"{key} {text_of(item)}" for key, item in value.items())
    if isinstance(value, list | tuple | set):
        return " ".join(text_of(item) for item in value)
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    text = str(value)
    try:
        return text + " " + base64.b64decode(text, validate=True).decode(errors="replace")
    except ValueError:
        return text


def test_there_are_secrets_to_plant() -> None:
    assert {"coding_model_token", "marketplace_token", "image_model_token"} < PLANTED.keys()
    assert {"mail_password", "watch_key", "operator_secret"} < PLANTED.keys()
    assert {"hostinger_token", "hosting_secret"} < PLANTED.keys()


def test_a_whole_journey_leaks_nothing(planted: Shop, logs: io.StringIO) -> None:
    shop, model, pictures = planted, Listening(), Watched()
    shop.images, shop.sandboxes = pictures, FakeSandboxes()
    shop.client.put(f"{shop.path}/brief", json={**BRIEF, "currency": "USD"})
    shop.submit()
    shop.start()
    assert shop.work(model)["waiting_for"] == "confirm_business"
    summary = shop.summary()
    assert summary
    shop.post("brief/summary/confirm", {"revision": summary["revision"]})
    assert shop.work(model)["status"] == "succeeded"
    make(shop, "hero")
    approve(shop)
    assert build(shop, model)["status"] == "succeeded"
    shop.post("jobs", {"kind": "edit_store", "request": "Make the buttons square"})
    assert shop.work(model)["status"] == "succeeded"
    [change] = shop.client.get(f"{shop.path}/changes").json()
    assert shop.post(f"changes/{change['id']}/accept").status_code == 200
    version = shop.client.get(f"{shop.path}/versions").json()[0]
    assert publish(shop, version["id"])["status"] == "succeeded"
    # An error that repeats a secret, which is the most likely way for one to get out.
    model.broken = True
    shop.post("jobs", {"kind": "edit_store", "request": "Make it blue"})
    assert shop.work(model)["error"]["code"] == "unexpected"

    async def everything_kept() -> str:
        return text_of([await shop.db[name].find({}).to_list() for name in COLLECTIONS])

    pages = ("", "/brand", "/products", "/images", "/store", "/versions", "/deployments")
    pages += ("/jobs", "/changes", f"/changes/{change['id']}", "/orders", "/brief/summary")
    found = {
        "prompts": text_of(model.prompts),
        "picture prompts": text_of(pictures.asked),
        "sandboxes": text_of(shop.sandboxes.sent),
        "published stores": text_of([vars(r) for r in shop.publisher.releases.values()]),
        "the database": shop.call(everything_kept),
        "answers": text_of([shop.client.get(shop.path + page).text for page in pages]),
        "logs": logs.getvalue(),
    }
    assert "job stopped by an unexpected error" in found["logs"]
    assert HIDDEN in found["logs"]
    assert "storefront" in found["published stores"] or "package.json" in found["published stores"]
    for place, text in found.items():
        assert len(text) > 200, f"nothing was found in {place}, so nothing was checked"
        for mark in MARKS:
            assert mark not in text, f"a secret is in {place}"
    # The generated code is what the sandbox got, and none of it names a secret setting either.
    assert not any(name.upper() in found["sandboxes"] for name in SECRETS)


def test_the_operator_and_messages_leak_nothing(
    planted: Shop, logs: io.StringIO, tmp_path: Path
) -> None:
    """The keys of the overview, the watcher, and the email service, and the links in messages."""
    shop, settings = planted, planted.app.state.settings
    secret = new_secret()
    hide(secret)
    settings.operator_secret, settings.operator_account = SecretStr(secret), "owner@example.com"
    settings.mail_provider = "pretend"
    post = Mailbox(shop.app, shop.client, tmp_path)
    shop.client.post(f"{API}/auth/forgot", json={"email": "owner@example.com"})
    key = post.key("owner@example.com")
    right = code_at(secret, time.time())
    codes = [shop.client.post(f"{API}/operator/proof", json={"code": c}) for c in ("000000", right)]
    assert codes[-1].status_code == 204
    made = shop.client.post(f"{API}/operator/invitations", json={"email": "new@example.com"})
    invited = made.json()["link"].partition("#")[2]
    pages = ("overview", "accounts", "reports", "settings", "log", "leaks")
    answers = [shop.client.get(f"{API}/operator/{page}") for page in pages]
    assert {one.status_code for one in answers} == {200}
    answers += [shop.client.get(f"{API}/{page}") for page in ("account", "auth/options", "notes")]
    watcher = {"X-Watch-Key": PLANTED["watch_key"]}
    answers += [shop.client.get("/status", headers=watcher), shop.client.get("/status")]
    file = shop.client.post(f"{API}/account/download", json={"password": "a long test password"})
    with zipfile.ZipFile(io.BytesIO(file.content)) as packed:
        download = " ".join(text_of(packed.read(name)) for name in packed.namelist())

    async def everything_kept() -> str:
        return text_of([await shop.db[name].find({}).to_list() for name in COLLECTIONS])

    found = {
        "the database": shop.call(everything_kept),
        "answers": " ".join(one.text for one in answers),
        "the download": download,
        "logs": logs.getvalue(),
    }
    for place, text in found.items():
        assert len(text) > 200, f"nothing was found in {place}, so nothing was checked"
        for mark in (*MARKS, secret, key, invited):
            assert mark not in text, f"a secret is in {place}"


def test_a_shoppers_details_stay_in_the_order(planted: Shop, logs: io.StringIO) -> None:
    """Name, phone, address, payment number, and private link (005, FR-413, NFR-402)."""
    shop, model = planted, Listening()
    shop.sandboxes = FakeSandboxes()
    goods = publish_shop(shop, "bee")
    make(shop, "hero")
    assert build(shop, model)["status"] == "succeeded"
    go_real(shop)
    store = FakeStore(lambda _: page("A page"))
    listening = logging.getLogger().handlers[:]
    with TestClient(create_shops(shop.app.state.settings, store, pause=60)) as running:
        logging.getLogger().handlers.extend(listening)  # a program that starts takes them away
        shopper = Shopper(running, "bee")
        typed = {"name": "Plantedname Shopper", "phone": "+252 61 5550199",
                 "address": "Plantedstreet 7", "email": "planted@example.com"}  # fmt: skip
        place = order_now(shop, shopper, goods[0], **typed)
        send(shopper, place, {"do": "paid", "reference": "PLANTEDNUMBER1"})
        assert "PLANTEDNUMBER1" in shopper.client.get(place).text
        # What the store's own program is asked, whatever a browser sends.
        shopper.client.get("/", headers={"Referer": f"https://bee.example{place}"})
        shopper.client.get("/products/anything")
    # The web server writes each visit.
    logging.getLogger("uvicorn.access").warning(
        '%s - "%s %s HTTP/%s" %d', "10.0.0.1:1", "GET", f"{place}?lang=so", "1.1", 200
    )
    shop.post("orders/1/step", {"to": "to_deliver", "revision": 2})
    shop.post("orders/search", {"text": "Plantedname"})
    shop.post("jobs", {"kind": "edit_store", "request": "Make the buttons square"})
    shop.work(model)

    async def kept(but: str) -> str:
        names = COLLECTIONS - {but}
        return text_of([await shop.db[name].find({}).to_list() for name in names])

    # The log of the test's own browser names every address. The program's own log must not.
    lines = [one for one in logs.getvalue().splitlines() if '"logger": "httpx' not in one]
    found = {
        "texts for the AI": text_of(model.prompts),
        "sandboxes": text_of(shop.sandboxes.sent),
        "the store's own program": text_of([vars(one) for one in [store]]),
        "everything but the order": shop.call(kept, "orders"),
        "logs": "\n".join(lines),
        "the status": shop.client.get("/status").text,
    }
    assert "/-/order/" in found["logs"] and HIDDEN in found["logs"]
    marks = ("Plantedname", "5550199", "Plantedstreet", "planted@", "PLANTEDNUMBER1")
    for where, text in found.items():
        for mark in (*marks, place.rpartition("/")[2]):
            assert mark not in text, f"a shopper's detail is in {where}"
    assert all(mark in shop.call(kept, "carts") for mark in marks if mark != "5550199")


def test_known_secrets_are_hidden_in_any_text() -> None:
    hide("a-very-private-key", "short")
    assert redact({"note": "using a-very-private-key now"}) == {"note": f"using {HIDDEN} now"}
    assert redact("short") == "short"  # hiding common words would make logs useless
    uri = "mongodb://user:s3cret-pass@host/"
    Settings(_env_file=None, mongodb_uri=SecretStr(uri), coding_model_token=SecretStr("tok-12345"))
    assert "s3cret-pass" not in redact("login with s3cret-pass failed")
    assert "tok-12345" not in redact("tok-12345")


def test_secrets_are_hidden_when_settings_are_printed() -> None:
    settings = Settings(
        _env_file=None,
        mongodb_uri=SecretStr("mongodb://a:b@c/"),
        **{name: SecretStr(value) for name, value in PLANTED.items()},
    )
    logging.getLogger("store_builder.test").warning("started", extra={"settings": settings})
    assert "PLANTED" not in f"{settings!r} {settings}"


async def test_a_real_sandbox_gets_no_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """The program that starts it holds them all, and the store looks for them inside."""
    for name in SECRETS:
        monkeypatch.setenv(name.upper(), f"PLANTED-{name}")
    sandboxes = DockerSandbox("store-builder-sandbox:dev")
    blocked, report = await try_to_escape(sandboxes, await example_store())
    assert blocked and "secrets:blocked" in report and "PLANTED" not in report


@pytest.fixture
def two(app: FastAPI, shop: Shop, checkpoints: Any) -> Iterator[tuple[Shop, Shop]]:
    """Two owners. The first one has something of every kind."""
    shop.make_products()
    make(shop, "hero")
    approve(shop)
    assert build(shop)["status"] == "succeeded"
    shop.post("jobs", {"kind": "edit_store", "request": "Make the buttons square"})
    assert shop.work(StandInModel())["status"] == "succeeded"
    second = create_app(app.state.settings)
    with TestClient(second, headers={"Origin": ORIGIN}) as client:
        yield shop, Shop(second, client, checkpoints, "other@example.com")


def test_another_owner_is_refused_everywhere(two: tuple[Shop, Shop], app: FastAPI) -> None:
    mine, other = two
    collections = ("jobs", "products", "store_images", "store_versions", "change_requests")
    ids = {
        "job_id": mine.records("jobs")[0]["_id"],
        "product_id": mine.records("products")[0]["_id"],
        "image_id": mine.records("store_images")[0]["_id"],
        "version_id": mine.records("store_versions")[0]["_id"],
        "change_id": mine.records("change_requests", {"status": "ready"})[0]["_id"],
        "number": 1,  # an order
        "request_id": uuid4(),  # a request for help with it
        "review_id": uuid4(),  # test_rules.py tries it with a real one
        "code_id": uuid4(),  # test_discounts.py tries it with a real one
        "photo_id": uuid4(),  # test_photos.py tries it with a real one
        "helper_id": uuid4(),  # test_helpers.py tries it with a real one
        "draft_id": uuid4(),  # test_photo_drafts.py tries it with a real one
        "news_id": uuid4(),  # test_newsletters.py tries both with real ones
        "reader_id": uuid4(),
    }
    [store] = [s for s in mine.records("stores") if s.get("current_version_id")]

    def saved() -> list[Any]:
        rows = [mine.records(name, {"store_id": store["_id"]}) for name in collections]
        return [rows, mine.records("stores", {"_id": store["_id"]})]

    before, checked = saved(), 0
    theirs, own = (one.path.rsplit("/", 1)[1] for one in (mine, other))
    for path, operations in app.openapi()["paths"].items():
        if "{workspace_id}" not in path:
            continue
        parts = {name: str(value) for name, value in ids.items()}
        for method in operations:
            address = path.format(workspace_id=theirs, **parts)
            answer = other.client.request(method, address, json={})
            assert answer.status_code == 404, f"{method} {path} answered {answer.status_code}"
            checked += 1
            if any(f"{{{name}}}" in path for name in ids):
                # The same, but through the other owner's own workspace.
                answer = other.client.request(method, path.format(workspace_id=own, **parts))
                assert answer.status_code in (404, 409, 422), f"{method} {path}"
    assert checked > 40 and saved() == before
    # What came with real store owners is among them.
    known = " ".join(app.openapi()["paths"])
    for part in ("/offline", "/online", "/deletion", "/contact", "/orders/{number}/forget"):
        assert f"{{workspace_id}}{part}" in known, part
    assert theirs != own
