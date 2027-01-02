"""Creating a store, stopping halfway, and trying again (AX-04, AX-05)."""

import asyncio
import json
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.app import create_app
from store_builder.commerce import provisioning
from store_builder.commerce.versions import rebuild
from store_builder.core.database import JobQueueData, StoreData
from store_builder.jobs.worker import Worker
from store_builder.models_gateway.coding import ModelRefused
from store_builder.models_gateway.stand_in import _arrange
from store_builder.sandbox.provider import SandboxBroken, SandboxUnavailable
from store_builder.sandbox.proxy import read_catalog
from tests.conftest import ORIGIN
from tests.fakes.coding_model import BRAND, FakeModel, look
from tests.fakes.sandbox import GOOD, FakeSandboxes
from tests.integration.test_images import make
from tests.integration.test_storefront_api import approve
from tests.shop import Shop


def ready(shop: Shop) -> None:
    shop.make_products()
    approve(shop)


def build(shop: Shop, model: Any = None) -> dict:
    """Without pictures, which test_pictures_with_store.py is about."""
    settings = shop.app.state.settings
    before, settings.image_model_provider = settings.image_model_provider, "off"
    started = shop.post("jobs", {"kind": "build_store"})
    settings.image_model_provider = before
    assert started.status_code == 202, started.text
    return shop.work(model or FakeModel(_arrange))


def view(shop: Shop) -> Any:
    return shop.client.get(f"{shop.path}/store").json()


def own_store(shop: Shop) -> dict:
    [store] = shop.records("stores", {"workspace_id": UUID(shop.path.rsplit("/", 1)[1])})
    return store


def test_both_approvals_are_needed(shop: Shop) -> None:
    assert view(shop)["needs"] == ["brand", "products"]
    refused = shop.post("jobs", {"kind": "build_store"})
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "not_approved"
    assert refused.json()["error"]["next_action"] == "Approve your brand and your products first."
    shop.make_products()
    brand = shop.brand()
    assert shop.post("brand/approve", {"revision": brand["revision"]}).status_code == 200
    refused = shop.post("jobs", {"kind": "build_store"})
    assert refused.json()["error"]["next_action"] == "Approve your products first."
    assert not shop.records("store_versions")


def test_a_store_is_created_once(shop: Shop) -> None:
    ready(shop)
    assert view(shop) == {
        "created": False,
        "version": None,
        "own_design": False,
        "changed": False,
        "improved": False,
        "name": shop.brand()["name"],
        "products": len(shop.catalog()["products"]),
        "needs": [],
        "language": "en",
        "languages": ["en"],
        "listed": False,
        "can_be_listed": False,
        "pictures": len(shop.catalog()["products"]) + 1,
        "pictures_on": True,
        "ai_pictures": 0,
        "way": "idea",
        "look": None,
    }
    products = shop.records("products")
    job = build(shop)
    assert job["status"] == "succeeded", job
    steps = ["arrange_store", "design_change", "write_change", "check_change", "save_store"]
    assert [step["name"] for step in job["steps"]] == steps
    assert view(shop)["created"]
    store = own_store(shop)
    [version], [config] = shop.records("store_versions"), shop.records("store_configs")
    assert store["status"] == "provisioned" and store["current_version_id"] == version["_id"]
    assert store["public_access"] is False
    assert version["config_id"] == config["_id"] and version["number"] == 1
    # What was checked is what was saved.
    files = shop.call(rebuild, StoreData(shop.db, store["_id"]), version["_id"])
    assert shop.sandboxes.sent[0]["files"].keys() == files.keys()
    [checked] = shop.records("events", {"type": "store.checked"})
    assert [check["passed"] for check in checked["details"]["checks"]] == [True] * 3

    again = shop.post("jobs", {"kind": "build_store"})
    assert again.status_code == 409 and again.json()["error"]["code"] == "store_exists"
    assert len(shop.records("stores")) == len(shop.records("store_versions")) == 1
    assert shop.records("products") == products


@pytest.mark.parametrize("stopped_after", ["arrange_store", "check_store", "save_store"])
def test_a_stopped_setup_continues(shop: Shop, stopped_after: str) -> None:
    """The worker is stopped right after a step did its work, and another one takes over."""
    ready(shop)
    products = shop.records("products")
    names = {"arrange_store": "_arrange", "check_store": "_check_source", "save_store": "_save"}
    real = getattr(provisioning, names[stopped_after])
    # The standard storefront is only checked by itself when the store has no design of its own.
    designs: dict[str, Any] = (
        {"design": [ModelRefused("model_refused")]} if stopped_after == "check_store" else {}
    )
    model = FakeModel(_arrange, **designs)

    async def stopped() -> None:
        reached, forever = asyncio.Event(), asyncio.Event()

        async def work_then_hang(*args: Any) -> None:
            await real(*args)
            reached.set()
            await forever.wait()

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(provisioning, names[stopped_after], work_then_hang)
            worker = Worker(JobQueueData(shop.db), services=shop.services(model))
            running = asyncio.create_task(worker.run_next())
            async with asyncio.timeout(60):
                await reached.wait()
            running.cancel()
            await asyncio.wait({running})

    shop.app.state.settings.image_model_provider = "off"
    assert shop.post("jobs", {"kind": "build_store"}).status_code == 202
    shop.app.state.settings.image_model_provider = "stand_in"
    shop.call(stopped)
    assert shop.job()["status"] == "queued"
    done = shop.work(model)
    assert done["status"] == "succeeded", done
    assert len(model.requests) == 1  # the AI is not asked again
    assert len(shop.records("stores")) == 1
    assert len(shop.records("store_configs")) == len(shop.records("store_versions")) == 1
    assert shop.records("products") == products
    assert shop.sandboxes.open_now == 0


FAILED = {"check": "types", "ok": False, "output": "src/x.tsx(3,1): error TS1: Bad.", "seconds": 1}


@pytest.mark.parametrize(
    ("messages", "code", "problem"),
    [
        ([FAILED], "checks_failed", "src/x.tsx, line 3: Bad."),
        ([GOOD[0]], "checks_failed", "It stopped early"),
        ([GOOD[1]], "checks_failed", "could not be read"),
        ([SandboxBroken("noise")], "checks_failed", "could not be read"),
        ([SandboxUnavailable("Docker is off")], "sandbox_unavailable", None),
        ([{"problem": "outdated"}], "sandbox_unavailable", None),
    ],
)
def test_a_failed_check_creates_nothing_and_can_be_repeated(
    shop: Shop, messages: list[Any], code: str, problem: str | None
) -> None:
    ready(shop)
    shop.sandboxes = FakeSandboxes(*messages)
    job = build(shop)
    assert job["status"] == "failed" and job["error"]["code"] == code
    assert job["error"]["work_saved"] and "src/" not in str(job["error"])
    assert not shop.records("store_versions") and own_store(shop)["status"] == "draft"
    found = shop.records("events", {"type": "store.checked"})
    if problem:
        assert problem in str(found[0]["details"]["checks"])
    shop.sandboxes = FakeSandboxes()
    assert build(shop)["status"] == "succeeded"
    assert len(shop.records("store_versions")) == 1


def test_a_change_during_the_checks_is_noticed(shop: Shop) -> None:
    ready(shop)

    class Slow(FakeSandboxes):
        async def receive(self) -> Any:
            await shop.db["products"].update_many({}, {"$set": {"category": "Another"}})
            return await super().receive()

    shop.sandboxes = Slow()
    assert build(shop)["error"]["code"] == "content_changed"
    assert not shop.records("store_versions")


def test_two_stores_keep_to_themselves(app: FastAPI, shop: Shop, checkpoints: Any) -> None:
    ready(shop)
    picture = make(shop)
    shop.post(f"images/{picture['id']}/keep")
    assert build(shop)["status"] == "succeeded"
    first = own_store(shop)
    second_app = create_app(app.state.settings)
    with TestClient(second_app, headers={"Origin": ORIGIN}) as client:
        other = Shop(second_app, client, checkpoints, "other@example.com")
        other.submit()
        other.make_products(FakeModel({**BRAND, **look("Nordic Thread")}))
        approve(other)
        assert build(other)["status"] == "succeeded"
        second = own_store(other)
        assert client.get(f"{shop.path}/store").status_code == 404

        mine, theirs = StoreData(shop.db, first["_id"]), StoreData(shop.db, second["_id"])
        versions = {v["store_id"]: v for v in shop.records("store_versions")}
        assert len(versions) == 2
        assert len({v["storefront_commit"] for v in versions.values()}) == 1  # one shared code
        one = shop.call(rebuild, mine, versions[first["_id"]]["_id"])
        two = shop.call(rebuild, theirs, versions[second["_id"]]["_id"])
        assert [path for path in one if one[path] != two[path]] == ["store.config.json"]

        def catalog(store: StoreData, public_id: str, path: str = "/products") -> Any:
            address = f"/storefront/v1/stores/{public_id}{path}"
            return shop.call(read_catalog, store, public_id, "GET", address)

        ours = json.loads(catalog(mine, first["public_id"])[2])
        others = json.loads(catalog(theirs, second["public_id"])[2])
        assert ours and others
        assert not {p["id"] for p in ours} & {p["id"] for p in others}
        assert not {"cost_minor", "supplier_name", "url"} & ours[0].keys()

        # The sandbox of one store asks for the other one, or for anything else.
        start = f"/storefront/v1/stores/{first['public_id']}"
        good = [f"{start}/products/{ours[0]['slug']}", f"{start}/images/{picture['id']}"]
        for path in good:
            status, _, body = shop.call(read_catalog, mine, first["public_id"], "GET", path)
            assert status == 200 and body
        for method, path in [
            ("GET", f"/storefront/v1/stores/{second['public_id']}/products"),
            ("POST", f"{start}/products"),
            ("GET", f"{start}/products/{others[0]['slug']}x"),
            ("GET", f"{start}/images/{UUID(int=0)}"),
            ("GET", f"{start}/../{second['public_id']}/products"),
            ("GET", f"{start}/products?x=1"),
            ("GET", "/api/v1/auth/me"),
            ("GET", "http://example.com/"),
            ("GET", None),
        ]:
            answer = shop.call(read_catalog, mine, first["public_id"], method, path)
            assert answer[0] == 404, path
