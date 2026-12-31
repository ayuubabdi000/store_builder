"""Restarts at every step of every kind of work, old versions, and history (NFR-006 to NFR-008).

A worker is stopped as soon as a step begins, and once more when its work is done but not yet
recorded. Another worker, which remembers nothing, then takes over.
"""

import asyncio
from collections.abc import Callable, Iterator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import pytest

from store_builder.commerce.versions import CONFIG_FILE, checksum, rebuild
from store_builder.core.database import JobQueueData, StoreData
from store_builder.core.events import job_history
from store_builder.jobs.queue import ClaimedJob, claim_next
from store_builder.jobs.worker import Worker
from store_builder.marketplace import finding
from store_builder.marketplace.base import Candidate
from store_builder.models_gateway.stand_in import StandInModel
from tests.integration.test_deployments import Hosting, publish, view
from tests.integration.test_images import make
from tests.integration.test_provisioning import build, own_store
from tests.integration.test_storefront_api import approve
from tests.shop import BRIEF, Shop


def confirm(shop: Shop) -> None:
    """Up to the moment when the brand and the products are made."""
    shop.client.put(f"{shop.path}/brief", json={**BRIEF, "currency": "USD"})
    shop.submit()
    shop.start()
    assert shop.work(StandInModel())["waiting_for"] == "confirm_business"
    summary = shop.summary()
    assert summary
    shop.post("brief/summary/confirm", {"revision": summary["revision"]})


def approved(shop: Shop) -> None:
    confirm(shop)
    assert shop.work(StandInModel())["status"] == "succeeded"
    approve(shop)


def provisioned(shop: Shop) -> None:
    approved(shop)
    assert build(shop, StandInModel())["status"] == "succeeded"


def with_a_picture(shop: Shop) -> None:
    provisioned(shop)
    picture = make(shop, "hero")
    shop.post(f"images/{picture['id']}/keep")


def sells_already(shop: Shop) -> None:
    """As if this owner had said so at the beginning (012)."""
    approved(shop)

    async def change() -> None:
        await shop.db["stores"].update_one({}, {"$set": {"way": "own"}})

    shop.call(change)


def start_edit(shop: Shop) -> Any:
    return shop.post("jobs", {"kind": "edit_store", "request": "Make the buttons square"})


def start_publish(shop: Shop) -> Any:
    version = shop.client.get(f"{shop.path}/versions").json()[0]
    return shop.post(f"versions/{version['id']}/deploy")


def start(kind: str) -> Callable[[Shop], Any]:
    return lambda shop: shop.post("jobs", {"kind": kind})


# What comes before, how the work starts (None: it waits already), and its steps.
WORK: dict[str, tuple[Callable[[Shop], None], Callable[[Shop], Any] | None, tuple[str, ...]]] = {
    "create_store": (confirm, None, ("brand", "search", "product", "review_content")),
    "build_store": (
        approved,
        start("build_store"),
        (
            "make_pictures",
            "arrange_store",
            "design_change",
            "write_change",
            "check_change",
            "save_store",
        ),
    ),
    "edit_store": (provisioned, start_edit, ("design_change", "write_change", "check_change")),
    "update_store": (
        with_a_picture,
        start("update_store"),
        ("arrange_store", "check_store", "save_store"),
    ),
    "make_own_store": (
        sells_already,
        start("make_own_store"),
        ("arrange_store", "check_store", "save_store"),
    ),
    "publish_store": (
        provisioned,
        start_publish,
        ("prepare_publish", "upload_store", "test_store", "go_live"),
    ),
}
CASES = [(kind, step) for kind, (_, _, steps) in WORK.items() for step in steps]
# What the owner approved or made earlier. Work that is stopped may never change it.
KEPT = ("briefs", "brand_profiles", "products", "store_configs", "store_versions", "store_images")


# A new store gives a picture to each product without one, and nothing else on it may change.
PICTURE = ("image", "revision")


def kept(shop: Shop, kind: str) -> dict[Any, Any]:
    found = {one["_id"]: one for name in KEPT for one in shop.records(name)}
    if kind == "build_store":
        for product in shop.records("products"):
            same = {key: value for key, value in product.items() if key not in PICTURE}
            found[product["_id"]] = same
    return found


def stop_at(shop: Shop, wanted: str, moment: str) -> None:
    """Runs one worker, and stops it like a server does, in the middle of this step."""

    async def run() -> None:
        reached, real = asyncio.Event(), ClaimedJob.step

        @asynccontextmanager
        async def step(self: ClaimedJob, name: str) -> Any:
            async with real(self, name):
                if name == wanted and moment == "begun":
                    reached.set()
                    await asyncio.Event().wait()
                yield
                if name == wanted:  # everything is done, but nobody has written that down
                    reached.set()
                    await asyncio.Event().wait()

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(ClaimedJob, "step", step)
            worker = Worker(JobQueueData(shop.db), services=shop.services(StandInModel()))
            running = asyncio.create_task(worker.run_next())
            async with asyncio.timeout(60):
                await reached.wait()
            running.cancel()
            await asyncio.wait({running})

    shop.call(run)


@pytest.mark.parametrize("moment", ["begun", "done"])
@pytest.mark.parametrize(("kind", "step"), CASES)
def test_work_continues_after_a_restart(shop: Shop, kind: str, step: str, moment: str) -> None:
    prepare, begin, _ = WORK[kind]
    shop.publisher = Hosting(shop)
    prepare(shop)
    before = kept(shop, kind)
    if begin:
        started = begin(shop)
        assert started.status_code == 202, started.text
    stop_at(shop, step, moment)
    assert shop.job()["kind"] == kind and shop.job()["status"] == "queued"
    # Everything that was there before is still exactly the same.
    now = kept(shop, kind)
    assert {key: now.get(key) for key in before} == before

    done = shop.work(StandInModel())
    assert done["status"] == "succeeded", done
    assert [s["status"] for s in done["steps"]] == ["done"] * len(done["steps"])
    now = kept(shop, kind)
    assert {key: now.get(key) for key in before if key in now} == {
        key: one for key, one in before.items() if key in now
    }
    # Nothing was made twice.
    numbers = [version["number"] for version in shop.records("store_versions")]
    assert sorted(numbers) == list(range(1, len(numbers) + 1))
    if kind == "publish_store":
        assert shop.publisher.created == 1 and view(shop)["live_version"] == 1
        assert len(shop.records("deployments")) == 1
    if kind == "build_store":
        images = shop.records("store_images", {"current": True})
        assert len(images) == len(shop.records("products", {"status": "approved"})) + 1
    if kind == "create_store":
        assert len(shop.records("brand_profiles")) == 1
        slugs = [product["slug"] for product in shop.records("products")]
        assert len(set(slugs)) == len(slugs) >= 6


def test_half_of_a_search_is_never_taken_for_all_of_it(shop: Shop) -> None:
    """Otherwise a store would get fewer products after a restart."""
    shop.start()

    async def work() -> None:
        job = await claim_next(
            JobQueueData(shop.db), timedelta(minutes=1), shop.services(StandInModel())
        )
        assert job
        found = await shop.search.search_text("candle", None)
        assert len(found) > 3

        def stopped() -> Iterator[Candidate]:
            yield from found[:2]
            raise asyncio.CancelledError

        with pytest.raises(asyncio.CancelledError):
            await finding.keep(job, stopped(), "Candles")
        assert await finding.kept(job, "Candles") == []

        await finding.keep(job, found[:3], "Candles")
        await finding.keep(job, found[:3], "Candles")  # repeated after a restart
        assert await finding.kept(job, "Candles") == found[:3]
        await finding.keep(job, [*found, found[-1]], "Gifts")  # the same results, and new ones
        assert await finding.kept(job, "Gifts") == found[3:]
        assert await finding.kept(job, "Candles") == found[:3]

    shop.call(work)


def test_an_old_version_can_be_made_again(shop: Shop) -> None:
    """After a new design, a new brand, new prices, and a new worker (NFR-008)."""
    shop.publisher = Hosting(shop)
    provisioned(shop)
    store = StoreData(shop.db, own_store(shop)["_id"])
    [first] = shop.records("store_versions")
    original = shop.call(rebuild, store, first["_id"])

    start_edit(shop)
    shop.work(StandInModel())
    change = shop.client.get(f"{shop.path}/changes").json()[0]
    shop.post(f"changes/{change['id']}/accept")
    brand = shop.brand()
    fields = ("revision", "name", "tagline", "description", "voice", "colors", "font")
    edited = {**{key: brand[key] for key in fields}, "name": "Another name"}
    saved = shop.client.put(f"{shop.path}/brand", json=edited)
    assert saved.status_code == 200, saved.text
    shop.post("brand/approve", {"revision": saved.json()["revision"]})
    shop.post("jobs", {"kind": "update_store"})
    assert shop.work(StandInModel())["status"] == "succeeded"
    product = shop.catalog()["products"][0]
    shop.client.delete(f"{shop.path}/products/{product['id']}")
    assert len(shop.records("store_versions")) == 3

    again = shop.call(rebuild, store, first["_id"])
    assert again == original and checksum(again) == first["checksum"]
    assert brand["name"].encode() in again[CONFIG_FILE]
    # What it sold at that time was kept with it.
    [same] = shop.records("store_versions", {"number": 1})
    assert same["catalog_snapshot"] == first["catalog_snapshot"]
    assert product["name"] in str(first["catalog_snapshot"])
    latest = shop.records("store_versions", {"number": 3})[0]
    assert shop.call(rebuild, store, latest["_id"]) != original
    # It can still be published.
    assert publish(shop, str(first["_id"]))["status"] == "succeeded"
    assert view(shop)["live_version"] == 1


def test_one_job_id_finds_the_whole_history(shop: Shop) -> None:
    """Who, when, which store, every step, every answer of an agent, and the end (NFR-006)."""
    shop.publisher = Hosting(shop)
    provisioned(shop)
    store = own_store(shop)
    [owner] = shop.records("users")
    expected = {
        "create_store": {"agent.attempt", "agent.handoff", "job.waiting", "job.resumed"},
        "build_store": {"agent.attempt", "store.checked", "store.created"},
        "edit_store": {"agent.attempt", "store.checked"},
        "publish_store": {"approval.recorded", "deployment.started", "deployment.finished"},
    }
    start_edit(shop)
    stop_at(shop, "write_change", "begun")
    shop.work(StandInModel())
    start_publish(shop)
    shop.work(StandInModel())
    for job in shop.records("jobs"):
        events = shop.call(job_history, StoreData(shop.db, store["_id"]), job["_id"])
        kinds = [event["type"] for event in events]
        always = {"job.queued", "job.claimed", "job.step_started", "job.step_finished"}
        assert always | expected[job["kind"]] <= set(kinds), job["kind"]
        assert kinds[0] in ("job.queued", "approval.recorded") and kinds[-1] == "job.succeeded"
        for event in events:
            assert event["store_id"] == store["_id"] and event["user_id"] == owner["_id"], event
            assert event["job_id"] == job["_id"] and event["created_at"]
        assert events == sorted(events, key=lambda event: event["created_at"])
        steps = {e["details"]["step"] for e in events if e["type"] == "job.step_finished"}
        assert steps == {step["name"] for step in job["steps"]}
    # A restart is part of the history too.
    [edit] = shop.records("jobs", {"kind": "edit_store"})
    history = shop.call(job_history, StoreData(shop.db, store["_id"]), edit["_id"])
    assert [e["type"] for e in history].count("job.claimed") == 2
    assert "job.released" in [e["type"] for e in history]
