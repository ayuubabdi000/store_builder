"""Only the owner of a store can open its preview (FR-031, AX-08)."""

import asyncio
import base64
import time
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from store_builder.app import create_app
from store_builder.core.config import Settings
from store_builder.core.database import AccountData, DatabaseUnavailable, StoreData
from store_builder.previews import links
from store_builder.previews.gateway import create_gateway
from store_builder.previews.links import Signer
from store_builder.previews.running import AllBusy, Previews
from tests.conftest import ORIGIN
from tests.fakes.sandbox import FakeSandboxes, FakeStore
from tests.integration.test_provisioning import build, own_store, ready
from tests.shop import Shop

HTML = {"content-type": "text/html", "set-cookie": "theirs=1", "x-other": "1"}


def answer(body: str = "the store", status: int = 200, **headers: str) -> dict[str, Any]:
    content = base64.b64encode(body.encode()).decode()
    return {"status": status, "headers": {**HTML, **headers}, "body": content}


class Visitor:
    """A browser at the preview's address. It keeps the cookie that the gateway gives it."""

    def __init__(self, client: TestClient, link: str) -> None:
        parts = urlsplit(link)
        self.client, self.host, self.link = client, parts.netloc, parts.path
        self.cookie = ""

    def get(self, path: str = "/", **headers: str) -> Any:
        sent = {"Host": self.host, "Cookie": self.cookie, **headers}
        return self.client.get(path, headers=sent, follow_redirects=False)

    def open(self) -> Any:
        opened = self.get(self.link)
        self.cookie = opened.headers.get("set-cookie", "").split(";")[0]
        return opened

    def loaded(self, path: str = "/", **headers: str) -> Any:
        for _ in range(100):
            page = self.get(path, **headers)
            if "is opening" not in page.text:
                return page
            time.sleep(0.05)
        raise AssertionError("the preview never started")


@pytest.fixture
def store() -> FakeStore:
    return FakeStore(lambda _: answer())


@pytest.fixture
def gateway(app: FastAPI, store: FakeStore) -> Iterator[TestClient]:
    with TestClient(create_gateway(app.state.settings, store)) as client:
        yield client


def link(shop: Shop) -> str:
    made = shop.post("previews")
    assert made.status_code == 201, made.text
    return str(made.json()["address"])


def created(shop: Shop) -> Shop:
    ready(shop)
    assert build(shop)["status"] == "succeeded"
    return shop


def test_the_owner_sees_the_store(shop: Shop, gateway: TestClient, store: FakeStore) -> None:
    assert shop.post("previews").json()["error"]["code"] == "no_store"
    created(shop)
    owner = Visitor(gateway, link(shop))
    # One address for all of its versions, because each address needs a certificate.
    workspace = own_store(shop)["workspace_id"]
    assert owner.host == f"{workspace.hex}.preview.localhost:8001"
    opened = owner.open()
    assert opened.status_code == 303 and opened.headers["location"] == "/"
    for part in ("__Host-", "HttpOnly", "Secure", "SameSite=None", "Partitioned"):
        assert part in opened.headers["set-cookie"]
    page = owner.loaded("/products?sort=price", Authorization="x", RSC="1")
    assert page.text == "the store" and page.status_code == 200
    # The store learns nothing about the visitor, and cannot set a cookie.
    asked = store.sent[-1]
    assert asked["path"] == "/products?sort=price" and asked["headers"].keys() <= {
        "accept",
        "rsc",
        "x-store-address",
    }
    assert "set-cookie" not in page.headers and "x-other" not in page.headers
    assert page.headers["cache-control"] == "no-store"
    assert f"frame-ancestors {ORIGIN}" in page.headers["content-security-policy"]
    assert store.sent[0]["store"] == own_store(shop)["public_id"]
    assert gateway.post("/", headers={"Host": owner.host}).status_code == 405
    assert store.starts == 1


def test_nobody_else_can_open_it(
    app: FastAPI, shop: Shop, gateway: TestClient, store: FakeStore, checkpoints: Any
) -> None:
    created(shop)
    address = link(shop)
    outsider = TestClient(app, headers={"Origin": ORIGIN})
    assert outsider.post(f"{shop.path}/previews").status_code == 401  # signed out
    second = create_app(app.state.settings)
    with TestClient(second, headers={"Origin": ORIGIN}) as client:
        other = Shop(second, client, checkpoints, "other@example.com")
        assert client.post(f"{shop.path}/previews").status_code == 404  # another account

        owner = Visitor(gateway, address)
        assert owner.get("/").status_code == 403  # the address alone shows nothing
        assert owner.open().status_code == 303
        thief = Visitor(gateway, address)
        assert thief.open().status_code == 403  # the link was used
        assert thief.get("/").status_code == 403

        # The other account has a store and a preview of its own, which open nothing here.
        created(other)
        stranger = Visitor(gateway, link(other))
        assert stranger.open().status_code == 303
        assert stranger.loaded().status_code == 200
        stranger.host = owner.host
        assert stranger.get("/").status_code == 403
        assert stranger.get(urlsplit(link(other)).path).status_code == 403

    assert owner.loaded().status_code == 200
    kept = owner.cookie
    name, _, value = kept.partition("=")
    content, _, seal = value.partition(".")
    for changed in ("", f"{name}=x", f"{name}={content}.", f"{name}={content[:-4]}AAAA.{seal}"):
        owner.cookie = changed
        assert owner.get("/").status_code == 403
    owner.cookie = kept
    for host in ("localhost:8001", "preview.localhost:8001", "x." + owner.host):
        assert owner.get("/", Host=host).status_code == 403
    assert owner.get("/").status_code == 200


def test_signing_out_ends_it(shop: Shop, gateway: TestClient) -> None:
    created(shop)
    owner, unused = Visitor(gateway, link(shop)), Visitor(gateway, link(shop))
    owner.open()
    assert owner.loaded().status_code == 200
    assert shop.client.post("/api/v1/auth/sign-out").status_code == 204
    assert owner.get("/").status_code == 403
    assert unused.open().status_code == 403


def test_it_ends_after_a_while(
    shop: Shop, gateway: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    created(shop)
    owner = Visitor(gateway, link(shop))
    owner.open()
    assert owner.loaded().status_code == 200
    late, now = Visitor(gateway, link(shop)), time.time()
    monkeypatch.setattr(links.time, "time", lambda: now + 61)
    assert late.open().status_code == 403
    assert owner.get("/").status_code == 200
    monkeypatch.setattr(links.time, "time", lambda: now + 31 * 60)
    assert owner.get("/").status_code == 403


def test_the_store_cannot_misuse_the_gateway(
    shop: Shop, gateway: TestClient, store: FakeStore
) -> None:
    created(shop)
    owner = Visitor(gateway, link(shop))
    owner.open()
    assert owner.loaded().status_code == 200
    loose = {"content-security-policy": "default-src *", "refresh": "0;url=http://bad.test"}
    store.page = lambda _: answer(**loose)
    page = owner.get("/")
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert "refresh" not in page.headers
    for place in ("https://bad.test/", "//bad.test", "/\\bad.test"):
        store.page = lambda _, place=place: answer(status=307, location=place)
        assert "location" not in owner.get("/").headers
    store.page = lambda _: answer(status=307, location="/products")
    assert owner.get("/").headers["location"] == "/products"
    for wrong in ({"status": 99}, {"status": 200, "headers": [], "body": ""}, {"body": 7}, {}):
        store.page = lambda _, wrong=wrong: wrong
        assert owner.get("/").status_code == 502
    store.page = lambda _: answer()
    assert owner.get("/").status_code == 200


def test_a_preview_that_cannot_start_says_so(app: FastAPI, shop: Shop) -> None:
    created(shop)
    boxes = FakeSandboxes({"problem": "build", "output": "secret path /app/work/src"})
    with TestClient(create_gateway(app.state.settings, boxes)) as client:
        owner = Visitor(client, link(shop))
        owner.open()
        page = owner.loaded()
        assert page.status_code == 502 and "Your store is safe" in page.text
        assert "/app" not in page.text
        assert owner.get("/").status_code == 502 and len(boxes.sent) == 1  # it does not go round
        again = Visitor(client, link(shop))
        again.open()
        again.loaded()
        assert len(boxes.sent) == 2


def test_a_short_outage_does_not_leave_an_error_behind(
    shop: Shop, gateway: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    created(shop)
    owner = Visitor(gateway, link(shop))
    working = AccountData.find_session_user

    async def away(*_: Any) -> None:
        raise DatabaseUnavailable("no answer from 10.0.0.9")

    # Both while it is opened, and while its page loads itself again.
    monkeypatch.setattr(AccountData, "find_session_user", away)
    waiting = owner.get(owner.link)
    assert waiting.status_code == 503 and waiting.headers["refresh"] == "2"
    assert "One moment" in waiting.text and "10.0.0.9" not in waiting.text
    monkeypatch.setattr(AccountData, "find_session_user", working)
    assert owner.open().status_code == 303
    monkeypatch.setattr(AccountData, "find_session_user", away)
    assert owner.get().headers["refresh"] == "2"
    monkeypatch.setattr(AccountData, "find_session_user", working)
    assert "the store" in owner.loaded().text


def test_only_a_few_run_at_once(shop: Shop, store: FakeStore) -> None:
    created(shop)
    first = own_store(shop)

    async def work() -> None:
        mine = StoreData(shop.db, first["_id"])
        previews = Previews(store, most=1)
        preview = previews.show(mine, first["current_version_id"])
        with pytest.raises(AllBusy):  # it is still starting
            previews.show(mine, first["_id"])
        while preview.state == "starting":  # noqa: ASYNC110
            await asyncio.sleep(0.01)
        assert previews.show(mine, first["current_version_id"]) is preview
        previews.show(mine, first["_id"])  # takes the place of the first
        await asyncio.sleep(0.05)
        assert preview.state == "ended"
        await previews.close()
        assert store.open_now == 0

    shop.call(work)


def test_links_and_views_are_not_the_same() -> None:
    signer = Signer("one")
    ids = {"version_id": uuid4(), "workspace_id": uuid4(), "user_id": uuid4(), "session": "00"}
    made = signer.issue("link", **ids)
    assert signer.read("link", made)
    assert signer.read("view", made) is None
    assert Signer("two").read("link", made) is None
    for text in ("", ".", "é.é", "a.b"):
        assert signer.read("link", text) is None


def test_unsafe_settings_are_refused() -> None:
    base: dict[str, Any] = {"mongodb_uri": "mongodb://x", "_env_file": None}
    with pytest.raises(ValidationError, match="another host name"):
        Settings(**base, preview_origin="http://localhost:8001")
    live = {
        **base,
        "app_env": "production",
        "coding_model_provider": "compatible",
        "image_model_provider": "off",
        "marketplace_provider": "apish",
        "deployment_provider": "server",
        "sandbox_runtime": "runsc",
        "preview_origin": "https://previews.test",
    }
    with pytest.raises(ValidationError, match="PREVIEW_SIGNING_SECRET"):
        Settings(**{**live, "shops_origin": "https://shops.test"})
    with pytest.raises(ValidationError, match="https"):
        Settings(**{**live, "preview_origin": "http://previews.test"})
    with pytest.raises(ValidationError, match="SHOPS_ORIGIN must use https"):
        Settings(**live)
    with pytest.raises(ValidationError, match="host name of its own"):
        Settings(**{**live, "shops_origin": "https://previews.test"})


def test_only_real_previews_get_a_certificate(shop: Shop, gateway: TestClient) -> None:
    ready(shop)
    build(shop)
    [version], store = shop.records("store_versions"), own_store(shop)
    base = "preview.localhost:8001"
    asked = {
        f"{store['workspace_id'].hex}.{base}": 200,
        f"{uuid4().hex}.{base}": 404,
        base: 404,
        f"x.{store['workspace_id'].hex}.{base}": 404,
        f"{version['_id'].hex}.{base}": 404,
        f"{store['workspace_id'].hex}.example.com": 404,
    }
    for domain, status in asked.items():
        assert gateway.get("/_certificate", params={"domain": domain}).status_code == status, domain
