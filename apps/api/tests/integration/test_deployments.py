"""Publishing a store: approval, unclear answers, failures, and restarts (AX-07, AX-09)."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.app import create_app
from store_builder.core.database import JobQueueData, StoreChange, StoreData, UnsafeQuery
from store_builder.core.errors import AppError
from store_builder.deployments import service
from store_builder.deployments.base import Built, PublishRefused, PublishUnavailable, Release
from store_builder.deployments.fake import FakePublisher
from store_builder.jobs.queue import cancel
from store_builder.jobs.worker import Worker
from tests.conftest import ORIGIN
from tests.fakes.coding_model import FakeModel
from tests.integration.test_provisioning import build, own_store, ready
from tests.shop import API, CONTACT, Shop

STEPS = ["prepare_publish", "upload_store", "test_store", "go_live"]


class Hosting(FakePublisher):
    """A hosting service with one fault. `faults` are taken from the front, one per call."""

    def __init__(self, shop: Shop, **faults: list[Any]) -> None:
        super().__init__(httpx.ASGITransport(app=shop.app))
        self.shop, self.faults = shop, faults
        self.created = 0
        self.seen: list[str] = []  # how the record looked at every question about the build

    def _next(self, call: str) -> Any:
        waiting = self.faults.get(call) or [None]
        fault = waiting.pop(0)
        if isinstance(fault, Exception):
            raise fault
        return fault

    async def create(self, release: Release) -> Built:
        self.created += 1
        built = await super().create(release)
        self._next("create")  # the build was made, but the answer may be lost
        return built

    async def read(self, built_id: str) -> Built:
        found = await self.shop.db["deployments"].find_one({"provider_id": built_id})
        self.seen.append(found["status"])
        return self._next("read") or await super().read(built_id)

    async def make_live(self, built_id: str, name: str) -> str:
        self._next("make_live")
        return await super().make_live(built_id, name)

    async def visit(self, address: str, path: str) -> tuple[int, str]:
        return self._next("visit") or await super().visit(address, path)


def created(shop: Shop) -> str:
    """A store with one checked version, which nobody else can see."""
    ready(shop)
    assert build(shop)["status"] == "succeeded"
    [version] = shop.records("store_versions")
    return str(version["_id"])


def add_version(shop: Shop, passed: bool = True, **changes: Any) -> str:
    """A later version, as Phase 7 will make them."""
    [first] = shop.records("store_versions", {"number": 1})
    version = {**first, "_id": uuid4(), "number": 2, "job_id": uuid4(), **changes}
    event = {
        "_id": uuid4(),
        "store_id": first["store_id"],
        "job_id": version["job_id"],
        "type": "store.checked",
        "details": {"checks": [{"name": "build", "passed": passed}]},
        "created_at": datetime.now(UTC),
    }

    async def save() -> None:
        await shop.db["store_versions"].insert_one(version)
        await shop.db["events"].insert_one(event)

    shop.call(save)
    return str(version["_id"])


def deploy(shop: Shop, version: str) -> Any:
    return shop.post(f"versions/{version}/deploy")


def publish(shop: Shop, version: str) -> dict:
    started = deploy(shop, version)
    assert started.status_code == 202, started.text
    done = shop.work(FakeModel())
    assert started.json()["job_id"] == done["id"]
    return done


def view(shop: Shop) -> Any:
    return shop.client.get(f"{shop.path}/deployments").json()


def shoppers_see(shop: Shop) -> int:
    public_id = own_store(shop)["public_id"]
    return shop.client.get(f"/storefront/v1/stores/{public_id}/products").status_code


def test_publishing_an_approved_version(shop: Shop) -> None:
    version = created(shop)
    assert view(shop) == {
        "available": True,
        "is_example": True,
        "url": None,
        "live_version": None,
        "deployments": [],
        "closed_for": [],
        "delete_at": None,
        "blocked": None,
        "waits": False,
        "server_lost": False,
    }
    [listed] = shop.client.get(f"{shop.path}/versions").json()
    assert listed["id"] == version and listed["number"] == 1
    assert listed["checks"] == ["types", "build", "pages"] and listed["products"] > 0
    assert shoppers_see(shop) == 404

    done = publish(shop, version)
    assert done["status"] == "succeeded", done
    assert [step["name"] for step in done["steps"]] == STEPS

    [approval] = shop.records("approvals", {"subject_type": "store_version"})
    [deployment] = shop.records("deployments")
    assert str(approval["subject_id"]) == version and approval["decision"] == "approved"
    assert deployment["approval_id"] == approval["_id"]
    store = own_store(shop)
    assert store["status"] == "live" and store["live_deployment_id"] == deployment["_id"]
    assert store["public_access"] is True and store["testing_until"] is None
    assert shoppers_see(shop) == 200

    now = view(shop)
    assert now["live_version"] == 1 and now["url"] == deployment["url"]
    assert [one["status"] for one in now["deployments"]] == ["live"]
    # The hosting service gets the store's files and two public values. Nothing secret.
    [release] = shop.publisher.releases.values()
    assert release.settings == {
        "STORE_API_URL": "http://127.0.0.1:8000",
        "STORE_PUBLIC_ID": store["public_id"],
    }
    kinds = [event["type"] for event in shop.records("events", {"job_id": UUID(done["id"])})]
    for kind in ("approval.recorded", "deployment.started", "deployment.finished"):
        assert kinds.count(kind) == 1, kind

    again = deploy(shop, version)
    assert again.status_code == 409 and again.json()["error"]["code"] == "already_live"


def test_publishing_needs_a_confirmed_address(shop: Shop) -> None:
    version = created(shop)

    async def forget() -> None:
        await shop.db["users"].update_many({}, {"$unset": {"confirmed_at": 1}})

    shop.call(forget)
    refused = deploy(shop, version)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "not_confirmed"
    assert not shop.records("deployments")
    shop.call(shop.confirm, "owner@example.com")
    assert deploy(shop, version).status_code == 202


def test_only_a_checked_version_of_this_store(shop: Shop) -> None:
    created(shop)
    unchecked = add_version(shop, passed=False)
    refused = deploy(shop, unchecked)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "not_checked"
    for unknown in (str(uuid4()), "not-an-id"):
        assert deploy(shop, unknown).status_code == 404
    assert not shop.records("deployments")
    assert not shop.records("approvals", {"subject_type": "store_version"})


def test_a_second_click_publishes_once(shop: Shop) -> None:
    version = created(shop)
    assert deploy(shop, version).status_code == 202
    second = deploy(shop, version)
    assert second.status_code == 409 and second.json()["error"]["code"] == "job_running"
    assert len(shop.records("deployments")) == 1
    assert len(shop.records("approvals", {"subject_type": "store_version"})) == 1


def test_another_owner_reaches_nothing(app: FastAPI, shop: Shop) -> None:
    version = created(shop)
    with TestClient(create_app(app.state.settings), headers={"Origin": ORIGIN}) as other:
        account = {"email": "other@example.com", "password": "a long test password"}
        assert other.post(f"{API}/auth/register", json=account).status_code == 201
        shop.call(shop.confirm, account["email"])
        assert other.post(f"{shop.path}/versions/{version}/deploy").status_code == 404
        assert other.get(f"{shop.path}/versions").status_code == 404
        assert other.get(f"{shop.path}/deployments").status_code == 404
        # Nor through a store of their own.
        mine = other.post(f"{API}/workspaces", json={"name": "Mine"}).json()["id"]
        other.put(f"{API}/workspaces/{mine}/contact", json=CONTACT)
        answer = other.post(f"{API}/workspaces/{mine}/versions/{version}/deploy")
        assert answer.status_code == 404
    assert not shop.records("deployments")


BROKEN_BUILD = Built("x", "https://x.example.test", "failed", "npm failed")
FAULTS: list[tuple[str, Callable[[], dict[str, list[Any]]]]] = [
    ("publish_build", lambda: {"read": [BROKEN_BUILD]}),
    ("publish_test", lambda: {"visit": [(500, "")] * 5}),
    # The page of another store or version must never pass.
    ("publish_test", lambda: {"visit": [(200, '{"store": "other", "version": "x"}')] * 5}),
    ("publish_refused", lambda: {"create": [PublishRefused("publish_refused")]}),
    ("publish_unavailable", lambda: {"make_live": [PublishUnavailable("no answer")]}),
    # Four good pages before it goes live, then the public address does not work.
    ("publish_test", lambda: {"visit": [None] * 4 + [(500, "")] * 5}),
    ("unexpected", lambda: {"visit": [None] * 4 + [RuntimeError("a mistake")]}),
]


@pytest.mark.parametrize(("code", "faults"), FAULTS)
def test_a_failed_first_publish_leaves_the_store_closed(
    shop: Shop, code: str, faults: Callable[[], dict[str, list[Any]]]
) -> None:
    version = created(shop)
    shop.publisher = Hosting(shop, **faults())
    done = publish(shop, version)
    assert done["status"] == "failed" and done["error"]["code"] == code, done
    store = own_store(shop)
    assert store["status"] == "provisioned" and store.get("live_deployment_id") is None
    assert store["public_access"] is False and shoppers_see(shop) == 404
    now = view(shop)
    assert now["url"] is None and now["live_version"] is None
    [failed] = now["deployments"]
    assert failed["status"] == "failed" and failed["problem"]

    shop.publisher = Hosting(shop)
    assert publish(shop, version)["status"] == "succeeded"
    assert [one["status"] for one in view(shop)["deployments"]] == ["live", "failed"]


@pytest.mark.parametrize(("code", "faults"), FAULTS)
def test_a_failure_keeps_the_earlier_version_online(
    shop: Shop, code: str, faults: Callable[[], dict[str, list[Any]]]
) -> None:
    first = created(shop)
    shop.publisher = Hosting(shop)
    assert publish(shop, first)["status"] == "succeeded"
    before, online = own_store(shop), dict(shop.publisher.live)
    second = add_version(shop)

    shop.publisher.faults = faults()
    done = publish(shop, second)
    assert done["status"] == "failed" and done["error"]["code"] == code, done
    assert own_store(shop) == before
    assert shop.publisher.live == online  # the address shows the first version (again)
    assert shoppers_see(shop) == 200
    now = view(shop)
    assert now["live_version"] == 1
    assert [one["status"] for one in now["deployments"]] == ["failed", "live"]

    assert publish(shop, second)["status"] == "succeeded"
    after = view(shop)
    assert after["live_version"] == 2 and after["url"] == now["url"]
    assert [one["status"] for one in after["deployments"]] == ["live", "failed", "replaced"]


def test_a_lost_answer_never_creates_a_second_one(shop: Shop) -> None:
    version = created(shop)
    shop.publisher = Hosting(shop, create=[PublishUnavailable("timeout")])
    assert publish(shop, version)["status"] == "succeeded"
    assert shop.publisher.created == 1


def test_an_unknown_status_is_shown_and_asked_again(shop: Shop) -> None:
    version = created(shop)
    lost = PublishUnavailable("status 503")
    shop.publisher = Hosting(shop, read=[lost, lost])
    assert publish(shop, version)["status"] == "succeeded"
    assert shop.publisher.seen == ["building", "status_unknown", "status_unknown"]
    assert shop.publisher.created == 1


def test_unknown_never_becomes_success(shop: Shop, monkeypatch: pytest.MonkeyPatch) -> None:
    version = created(shop)
    monkeypatch.setattr(service, "LONGEST_BUILD", 0.2)
    shop.publisher = Hosting(shop, read=[PublishUnavailable("status 503")] * 100_000)
    done = publish(shop, version)
    assert done["status"] == "failed" and done["error"]["code"] == "publish_slow"
    assert shoppers_see(shop) == 404


@pytest.mark.parametrize("stopped_in", ["_prepare", "_build", "_test", "_go_live"])
def test_a_stopped_publish_continues(shop: Shop, stopped_in: str) -> None:
    """The worker is stopped right after a step did its work, and another one takes over."""
    version = created(shop)
    shop.publisher = Hosting(shop)
    stop_during(shop, version, stopped_in)
    assert shop.job()["status"] == "queued"
    done = shop.work(FakeModel())
    assert done["status"] == "succeeded", done
    assert shop.publisher.created == 1
    [deployment] = shop.records("deployments")
    assert deployment["status"] == "live"
    assert len(shop.records("events", {"type": "deployment.finished"})) == 1


def stop_during(shop: Shop, version: str, function: str) -> None:
    real = getattr(service, function)

    async def stopped() -> None:
        reached, forever = asyncio.Event(), asyncio.Event()

        async def work_then_hang(*args: Any) -> None:
            await real(*args)
            reached.set()
            await forever.wait()

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(service, function, work_then_hang)
            worker = Worker(JobQueueData(shop.db), services=shop.services(FakeModel()))
            running = asyncio.create_task(worker.run_next())
            await asyncio.wait_for(reached.wait(), 20)
            running.cancel()
            await asyncio.wait({running})

    assert deploy(shop, version).status_code == 202
    shop.call(stopped)


def test_a_failure_after_a_restart_also_puts_the_earlier_version_back(shop: Shop) -> None:
    """The first worker moved the address and stopped. The second finds that a page is broken."""
    first = created(shop)
    shop.publisher = Hosting(shop)
    assert publish(shop, first)["status"] == "succeeded"
    online = dict(shop.publisher.live)
    second = add_version(shop)
    real = shop.publisher.make_live

    async def run_until_stopped() -> None:
        reached = asyncio.Event()

        async def move_then_hang(built_id: str, name: str) -> str:
            await real(built_id, name)
            reached.set()
            await asyncio.Event().wait()
            return ""

        shop.publisher.make_live = move_then_hang
        worker = Worker(JobQueueData(shop.db), services=shop.services(FakeModel()))
        running = asyncio.create_task(worker.run_next())
        await asyncio.wait_for(reached.wait(), 20)
        running.cancel()
        await asyncio.wait({running})

    assert deploy(shop, second).status_code == 202
    shop.call(run_until_stopped)
    assert shop.publisher.live != online
    shop.publisher.make_live = real
    shop.publisher.faults = {"visit": [(500, "")] * 5}
    assert shop.work(FakeModel())["status"] == "failed"
    assert shop.publisher.live == online


def test_cancelling_before_it_goes_live(shop: Shop) -> None:
    version = created(shop)
    stop_during(shop, version, "_build")
    assert shop.post(f"jobs/{shop.job()['id']}/cancel").status_code == 200
    assert [one["status"] for one in view(shop)["deployments"]] == ["cancelled"]
    assert publish(shop, version)["status"] == "succeeded"
    assert len(shop.records("approvals", {"subject_type": "store_version"})) == 1


def test_going_live_cannot_be_cancelled(shop: Shop) -> None:
    version = created(shop)
    codes: list[str] = []
    real = shop.publisher.make_live

    async def cancel_first(built_id: str, name: str) -> str:
        [job] = await shop.db["jobs"].find({"status": "running"}).to_list()
        store = StoreData(shop.db, job["store_id"])
        with pytest.raises(AppError) as refused:
            await cancel(store, job["_id"], uuid4())
        codes.append(refused.value.body.code)
        return await real(built_id, name)

    shop.publisher.make_live = cancel_first
    assert publish(shop, version)["status"] == "succeeded"
    assert codes == ["too_late"]


def test_a_changed_version_is_not_published(shop: Shop) -> None:
    created(shop)
    changed = add_version(shop, checksum="0" * 64)
    shop.publisher = Hosting(shop)
    done = publish(shop, changed)
    assert done["status"] == "failed" and done["error"]["code"] == "version_unusable"
    assert shop.publisher.created == 0


def test_another_hosting_service_does_not_take_over(shop: Shop) -> None:
    version = created(shop)
    shop.publisher.name = "server"
    done = publish(shop, version)
    assert done["status"] == "failed" and done["error"]["code"] == "publish_unavailable"
    assert view(shop)["deployments"][0]["status"] == "failed"


def test_time_to_test_ends_by_itself(shop: Shop) -> None:
    created(shop)
    store = StoreData(shop.db, own_store(shop)["_id"])
    for minutes, status in ((1, 200), (-1, 404)):
        until = datetime.now(UTC) + timedelta(minutes=minutes)
        shop.call(store.save_together, StoreChange({"testing_until": until}))
        assert shoppers_see(shop) == status


def test_the_store_record_is_protected(shop: Shop) -> None:
    store = StoreData(shop.db, own_store(shop)["_id"])
    for field in ("workspace_id", "public_id", "_id"):
        with pytest.raises(UnsafeQuery):
            shop.call(store.save_together, StoreChange({field: uuid4()}))


def test_publishing_can_be_off(app: FastAPI, shop: Shop) -> None:
    version = created(shop)
    app.state.settings.deployment_provider = "off"
    try:
        assert view(shop)["available"] is False and view(shop)["is_example"] is False
        refused = deploy(shop, version)
    finally:
        app.state.settings.deployment_provider = "fake"
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "publishing_off"
    assert not shop.records("deployments")
    assert not shop.records("approvals", {"subject_type": "store_version"})
