"""The AIs for products and for designs get the whole brand (009, FR-816)."""

from typing import Any

import pytest

from store_builder.agents import supervisor
from store_builder.models_gateway.stand_in import _arrange
from tests.fakes.coding_model import BRAND, FakeModel, plan
from tests.integration.test_provisioning import build
from tests.integration.test_storefront_api import approve
from tests.shop import BRIEF, Shop

LOOK = BRAND["look"]
WHOLE = {
    "tagline": BRAND["tagline"],
    "description": BRAND["description"],
    "tone": BRAND["voice"]["tone"],
    "words_to_use": BRAND["voice"]["use"],
    "words_to_avoid": BRAND["voice"]["avoid"],
    "colors": {name: code.lower() for name, code in LOOK["colors"].items()},
    "font": LOOK["font"],
    "style_words": LOOK["style_words"],
    "reason": BRAND["reason"],
}


def is_whole(brand: Any) -> None:
    assert brand and brand["name"]
    assert {name: value for name, value in brand.items() if name != "name"} == WHOLE


def confirmed(shop: Shop) -> None:
    """A plan that waits for the owner, and then their yes."""
    shop.client.put(f"{shop.path}/brief", json={**BRIEF, "currency": "USD"})
    shop.submit()
    shop.start()
    assert shop.work(FakeModel(plan()))["waiting_for"] == "confirm_business"
    summary = shop.summary()
    assert summary
    shop.post("brief/summary/confirm", {"revision": summary["revision"]})


def test_the_brand_comes_first_and_products_follow_it(shop: Shop) -> None:
    model = FakeModel(BRAND)
    shop.make_products(model)
    names = [step["name"] for step in shop.job()["steps"]]
    assert set(names[1:3]) == {"brand", "search"}
    assert [names[0], *names[3:]] == ["business", "product", "review_content"]
    written = model.sent("write")
    assert written
    for asked in [*written, *model.sent("pick")]:
        is_whole(asked["brand"])


def test_a_new_design(shop: Shop) -> None:
    shop.make_products()
    approve(shop)
    model = FakeModel(_arrange)
    assert build(shop, model)["status"] == "succeeded"
    [asked] = model.sent("design")
    is_whole(asked["brand"])


def test_samples_and_other_products(shop: Shop) -> None:
    shop.make_products()
    model = FakeModel(BRAND)
    started = shop.post("jobs", {"kind": "create_products", "request": "cheaper ones"})
    assert started.status_code == 202
    assert shop.work(model)["status"] == "succeeded"
    is_whole(model.sent("write")[0]["brand"])


def test_products_without_a_brand(shop: Shop) -> None:
    """A store from before can have products and no brand. Its products are still written."""
    shop.make_products()

    async def lose() -> None:
        await shop.db["brand_profiles"].delete_many({})

    shop.call(lose)
    model = FakeModel(BRAND)
    assert shop.post("jobs", {"kind": "create_products"}).status_code == 202
    assert shop.work(model)["status"] == "succeeded"
    assert model.sent("write")[0]["brand"] is None


def test_work_that_waited_during_an_update(shop: Shop, monkeypatch: pytest.MonkeyPatch) -> None:
    """It began when brand and products were made side by side, and goes on in the new order."""
    before = ["business.id", "confirm_business.ok"]
    with monkeypatch.context() as old:
        old.setitem(supervisor.READS, "product", before)
        confirmed(shop)
    model = FakeModel(BRAND)
    done = shop.work(model)
    assert done["status"] == "succeeded", done
    names = [step["name"] for step in done["steps"]]
    assert names.index("brand") < names.index("product")
    is_whole(model.sent("write")[0]["brand"])
    assert len(shop.records("brand_profiles")) == 1


def test_a_brand_that_fails_makes_no_products(shop: Shop) -> None:
    confirmed(shop)
    model = FakeModel("no brand")
    failed = shop.work(model)
    assert failed["status"] == "failed" and failed["error"]["code"] == "model_output_invalid"
    assert not shop.records("products")
