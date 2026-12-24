"""The Store Builder agent arranges approved content, and nothing else (FR-020)."""

import json
from typing import Any
from uuid import UUID

import pytest

from store_builder.agents.store_builder_agent import arrange_store
from store_builder.commerce.store_config import StoreConfig
from store_builder.core.database import JobQueueData, StoreData
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob, enqueue
from store_builder.jobs.worker import Worker
from store_builder.models_gateway.coding import ModelUnavailable
from store_builder.models_gateway.stand_in import _arrange
from tests.fakes.coding_model import FakeModel
from tests.integration.test_images import make
from tests.integration.test_storefront_api import approve
from tests.shop import Shop


def arrange(shop: Shop, model: Any) -> tuple[dict[str, Any], StoreConfig | None]:
    """Runs only this agent, and returns the job with what the agent made."""
    made: list[StoreConfig] = []

    async def run(job: ClaimedJob) -> None:
        made.append(await arrange_store(job))

    async def ready(_: StoreData) -> None: ...

    async def work() -> dict[str, Any]:
        workspace = {"workspace_id": UUID(shop.path.rsplit("/", 1)[1])}
        store_id = (await shop.db["stores"].find_one(workspace))["_id"]
        user = (await shop.db["users"].find_one({}))["_id"]
        job = await enqueue(StoreData(shop.db, store_id), "sample", 1, user)
        kinds = {"sample": JobKind(run=run, check=ready)}
        await Worker(JobQueueData(shop.db), kinds, services=shop.services(model)).run_next()
        return await shop.db["jobs"].find_one({"_id": job["_id"]})

    return shop.call(work), made[0] if made else None


def with_changes(**changes: Any) -> Any:
    return lambda data: {**_arrange(data), **changes}


def test_it_arranges_the_approved_store(shop: Shop) -> None:
    shop.make_products()
    picture = make(shop)
    shop.post(f"images/{picture['id']}/keep")
    approve(shop)
    model = FakeModel(_arrange)
    job, config = arrange(shop, model)
    assert job["status"] == "succeeded" and config
    brand = shop.client.get(f"{shop.path}/brand").json()
    assert config.brand.name == brand["name"]
    assert config.home[0].image and str(config.home[0].image.id) == picture["id"]
    assert config.commerce.currency == "USD" and config.commerce.delivery_area == "Nairobi"
    # The model never sees suppliers or real IDs.
    sent = json.dumps(model.data())
    for source in shop.records("product_sources"):
        assert str(source["product_id"]) not in sent
        assert not source.get("supplier_name") or source["supplier_name"] not in sent


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"collections": [{"name": "One", "products": ["p1", "p99"]}]}, "no product p99"),
        ({"collections": [{"name": "Candles", "products": ["p1"]}]}, "are in none"),
        ({"menu": [{"label": "Blog", "goes_to": "blog"}]}, '"blog" is not a page'),
        ({"home": [{"type": "banner", "heading": "Hi"}]}, "leave out banner"),
        ({"filters": ["option:Shoe size"]}, "not in the list of filters"),
        ({"footer": "Winner of 7 awards, and cheap"}, "nothing says 7"),
        ({"footer": "Our most popular candles"}, "nothing says popular"),
        (
            {"collections": [{"name": name, "category": "Candles"} for name in ("One", "Two")]},
            "already has a collection",
        ),
        ({"footer": "Write to hello@bee.example"}, "nothing says hello@bee.example"),
        ({"footer": "Never cheap"}, "avoids cheap"),
        ({"home": [{"type": "video", "heading": "Hi"}]}, "home.0.type"),
    ],
)
def test_a_wrong_answer_is_sent_back_with_the_reason(
    shop: Shop, changes: dict[str, Any], problem: str
) -> None:
    shop.make_products()
    approve(shop)
    model = FakeModel(with_changes(**changes), _arrange)
    job, config = arrange(shop, model)
    assert job["status"] == "succeeded" and config
    assert problem in model.requests[-1].messages[-1]["content"]
    assert shop.attempts()[-2:] == ["model_output_invalid", "accepted"]


@pytest.mark.parametrize(
    ("reply", "code"),
    [
        (with_changes(menu=[]), "model_output_invalid"),
        (ModelUnavailable("off"), "model_unavailable"),
    ],
)
def test_it_stops_after_three_tries(shop: Shop, reply: Any, code: str) -> None:
    shop.make_products()
    approve(shop)
    model = FakeModel(reply)
    job, config = arrange(shop, model)
    assert (job["status"], job["error_code"], config) == ("failed", code, None)
    assert len(model.requests) == 3


def test_nothing_is_arranged_without_both_approvals(shop: Shop) -> None:
    shop.make_products()
    brand = shop.client.get(f"{shop.path}/brand").json()
    shop.post("brand/approve", {"revision": brand["revision"]})
    model = FakeModel(_arrange)
    job, _ = arrange(shop, model)
    assert job["error_code"] == "not_approved" and model.requests == []


def test_the_owner_s_own_words_are_not_a_claim(shop: Shop) -> None:
    """A category can be called "Popular Candles", but nothing else becomes popular by that."""
    shop.make_products()

    async def rename() -> None:
        await shop.db["products"].update_many({}, {"$set": {"category": "Popular Candles"}})

    shop.call(rename)
    approve(shop)
    model = FakeModel(with_changes(footer="Our most popular candles"), _arrange)
    job, config = arrange(shop, model)
    assert job["status"] == "succeeded" and config
    assert config.collections[0].name == "Popular Candles"
    sent_back = model.requests[-1].messages[-1]["content"]
    assert "footer: nothing says popular" in sent_back and "collections." not in sent_back
