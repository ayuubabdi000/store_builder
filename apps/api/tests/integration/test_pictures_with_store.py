"""A new store has its pictures from the beginning, and only made ones are paid (009, US4)."""

# ruff: noqa: F401 (the fixtures come from other tests)

import asyncio
from collections.abc import Iterator
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI

from store_builder.core.database import JobQueueData, StoreData
from store_builder.credits.prices import price_of
from store_builder.images import jobs as making
from store_builder.jobs.queue import cancel
from store_builder.jobs.worker import Worker
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.stand_in import _arrange
from tests.crediting import give_plan, left, switch_on
from tests.fakes.coding_model import FakeModel
from tests.fakes.sandbox import FakeSandboxes
from tests.integration.test_images import Watched, make, spot
from tests.integration.test_provisioning import FAILED, own_store, ready, view
from tests.integration.test_without_a_plan import account_of, code, limits
from tests.shop import Shop


def build(shop: Shop, agreed: int | None = None) -> dict:
    begin(shop, agreed)
    return shop.work(FakeModel(_arrange))


def begin(shop: Shop, agreed: int | None = None) -> None:
    if agreed is not None:
        shop.client.headers["X-Credits"] = str(agreed)
    started = shop.post("jobs", {"kind": "build_store"})
    assert started.status_code == 202, started.text


def with_credits(shop: Shop) -> int:
    """Ready to make a store, with 100 credits. Returns how many pictures are missing."""
    ready(shop)
    shop.call(switch_on, shop.db)
    shop.call(give_plan, shop.db, account_of(shop), 100)
    return int(view(shop)["pictures"])


def credits(shop: Shop) -> int:
    return int(shop.call(left, shop.db, account_of(shop)))


def made(shop: Shop) -> list[dict]:
    return shop.records("store_images", {"status": "kept", "current": True})


def steps(job: dict) -> dict[str, str]:
    return {one["name"]: one["status"] for one in job["steps"]}


def test_every_product_and_the_main_picture(shop: Shop) -> None:
    missing = with_credits(shop)
    products = shop.catalog()["products"]
    assert missing == len(products) + 1 and view(shop)["pictures_on"]
    job = build(shop, 12 + missing)
    assert job["status"] == "succeeded" and steps(job)["make_pictures"] == "done"
    images = made(shop)
    assert sorted(one["kind"] for one in images) == ["hero", *["product"] * len(products)]
    # The first version has them already, and nothing has to be updated.
    [version] = shop.records("store_versions")
    assert {one["image"]["kind"] for one in version["catalog_snapshot"]} == {"image"}
    [config] = shop.records("store_configs")
    [hero] = [one for one in images if one["kind"] == "hero"]
    assert config["settings"]["home"][0]["image"]["id"] == str(hero["_id"])
    seen = view(shop)
    assert (seen["pictures"], seen["ai_pictures"], seen["changed"]) == (0, len(images), False)
    assert credits(shop) == 100 - 12 - missing
    # Nothing is public before the owner publishes it.
    assert own_store(shop)["public_access"] is False


def test_two_pictures_that_fail(shop: Shop) -> None:
    """They are not paid, their places say so, and the store is made."""
    missing = with_credits(shop)
    refused = ModelRefused("model_refused")
    shop.images = Watched(refused, refused)
    job = build(shop, 12 + missing)
    assert job["status"] == "succeeded" and steps(job)["make_pictures"] == "failed"
    assert len(made(shop)) == missing - 2 and view(shop)["pictures"] == 2
    assert credits(shop) == 100 - 12 - (missing - 2)
    [cost] = shop.records("job_costs", {"kind": "build_store"})
    assert cost["credits"] == 12 + missing - 2
    changes = shop.client.get("/api/v1/account/credits").json()["changes"]
    assert [(one["what"], one["amount"]) for one in changes[:2]] == [
        ("back", 2),
        ("held", -12 - missing),
    ]
    assert changes[1]["state"] == "charged"


def test_a_service_that_does_not_answer(shop: Shop) -> None:
    missing = with_credits(shop)
    shop.images = Watched(*[ModelUnavailable("busy")] * 50)
    job = build(shop, 12 + missing)
    assert job["status"] == "succeeded" and not made(shop)
    assert len(shop.images.asked) == 3  # the others are not tried, because they would fail too
    assert credits(shop) == 100 - 12


def test_a_service_that_is_off(shop: Shop, app: FastAPI) -> None:
    missing = with_credits(shop)
    app.state.settings.image_model_provider = "off"
    try:
        seen = view(shop)
        assert seen["pictures"] == missing and not seen["pictures_on"]
        job = build(shop, 12)
    finally:
        app.state.settings.image_model_provider = "stand_in"
    assert job["status"] == "succeeded" and "make_pictures" not in steps(job)
    assert credits(shop) == 100 - 12


def test_a_store_that_fails_costs_nothing(shop: Shop) -> None:
    missing = with_credits(shop)
    shop.sandboxes = FakeSandboxes(FAILED)
    assert build(shop, 12 + missing)["status"] == "failed"
    assert credits(shop) == 100
    # The pictures are there already, so the next try costs less.
    assert view(shop)["pictures"] == 0
    shop.sandboxes = FakeSandboxes()
    assert build(shop, 12)["status"] == "succeeded"
    assert credits(shop) == 88


def test_the_button_names_the_whole_price(shop: Shop) -> None:
    missing = with_credits(shop)
    shop.client.headers["X-Credits"] = "12"
    assert code(shop.post("jobs", {"kind": "build_store"})) == "price_changed"
    assert not shop.records("jobs", {"kind": "build_store"}) and credits(shop) == 100
    assert price_of("build_store", missing) == 12 + missing


def stop_after(shop: Shop, pictures: int, *, cancelled: bool) -> None:
    """The worker is stopped, or the owner stops the work, once so many are saved."""

    async def go() -> None:
        reached, forever, real, done = asyncio.Event(), asyncio.Event(), making._make, 0

        async def then_hang(*args: Any, **more: Any) -> None:
            nonlocal done
            await real(*args, **more)
            done += 1
            if done == pictures:
                reached.set()
                await forever.wait()

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(making, "_make", then_hang)
            worker = Worker(JobQueueData(shop.db), services=shop.services(FakeModel(_arrange)))
            running = asyncio.create_task(worker.run_next())
            async with asyncio.timeout(60):
                await reached.wait()
            if cancelled:
                [job] = await shop.db["jobs"].find({"status": "running"}).to_list()
                await cancel(StoreData(shop.db, job["store_id"]), job["_id"], job["requested_by"])
            running.cancel()
            await asyncio.wait({running})

    shop.call(go)


def test_a_worker_that_stops_in_the_middle(shop: Shop) -> None:
    missing = with_credits(shop)
    begin(shop, 12 + missing)
    stop_after(shop, 2, cancelled=False)
    first = {one["_id"] for one in made(shop)}
    assert len(first) == 2
    shop.images = Watched()
    assert shop.work(FakeModel(_arrange))["status"] == "succeeded"
    assert len(shop.images.asked) == missing - 2  # none is made twice
    assert first < {one["_id"] for one in made(shop)} and len(made(shop)) == missing
    assert credits(shop) == 100 - 12 - missing


def test_an_owner_who_stops_in_the_middle(shop: Shop) -> None:
    """The work is charged as before, but never a picture that was not made."""
    missing = with_credits(shop)
    begin(shop, 12 + missing)
    stop_after(shop, 2, cancelled=True)
    assert shop.job()["status"] == "cancelled"
    assert credits(shop) == 100 - 12 - 2


def test_what_the_owner_has_is_left_alone(shop: Shop) -> None:
    ready(shop)
    first, second = shop.catalog()["products"][:2]
    draft = make(shop, "product", first["id"])
    kept = make(shop, "product", second["id"])
    assert shop.post(f"images/{kept['id']}/keep").status_code == 200
    missing = view(shop)["pictures"]
    assert missing == len(shop.catalog()["products"]) - 1  # and the main picture
    assert build(shop)["status"] == "succeeded"
    assert spot(shop, "product", first["id"])["draft"]["id"] == draft["id"]
    assert spot(shop, "product", second["id"])["current"]["id"] == kept["id"]


def test_not_more_than_were_agreed(shop: Shop) -> None:
    """A place that becomes empty meanwhile is not filled, because nobody agreed to its price."""
    missing = with_credits(shop)
    first = shop.catalog()["products"][0]
    kept = make_and_keep(shop, first["id"])
    begin(shop, 12 + missing - 1)

    async def lose() -> None:
        gone = {"$set": {"current": False, "status": "discarded"}, "$unset": {"data": 1}}
        await shop.db["store_images"].update_one({"_id": UUID(kept)}, gone)

    shop.call(lose)
    assert shop.work(FakeModel(_arrange))["status"] == "succeeded"
    assert len(made(shop)) == missing - 1 and view(shop)["pictures"] == 1


def make_and_keep(shop: Shop, product_id: str) -> str:
    shop.client.headers["X-Credits"] = "1"
    image = make(shop, "product", product_id)
    assert shop.post(f"images/{image['id']}/keep").status_code == 200
    return str(image["id"])


def test_before_the_day_the_month_has_too_few(shop: Shop) -> None:
    """The store is made with the pictures that are left, instead of not at all."""
    ready(shop)
    who = account_of(shop)

    async def nearly_used() -> None:
        change = {"$set": {"limits": {"pictures": 3}}}
        await shop.db["users"].update_one({"_id": who}, change)

    shop.call(nearly_used)
    assert build(shop)["status"] == "succeeded"
    assert len(made(shop)) == 3
    assert shop.client.get("/api/v1/account").json()["use"]["pictures"]["used"] == 3
