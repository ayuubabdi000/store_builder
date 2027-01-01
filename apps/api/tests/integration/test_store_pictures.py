"""Pictures reach a store that exists already, and many can be made at once (FR-042, FR-043)."""

import io
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from store_builder.agents.schemas import TEST_NOTICES
from store_builder.agents.store_builder_agent import possible_sections
from store_builder.models_gateway.coding import ModelRefused
from store_builder.models_gateway.stand_in import StandInModel, _arrange
from tests.fakes.coding_model import FakeModel
from tests.fakes.sandbox import FakeSandboxes, page
from tests.integration.test_deployments import created, publish, shoppers_see
from tests.integration.test_deployments import view as published
from tests.integration.test_images import Watched, code, file, make, places, spot
from tests.integration.test_provisioning import own_store, view
from tests.integration.test_storefront_api import approve
from tests.shop import Shop


def keep(shop: Shop, kind: str) -> dict:
    picture = make(shop, kind)
    assert shop.post(f"images/{picture['id']}/keep").status_code == 200
    return picture


def update(shop: Shop, model: Any = None) -> dict:
    started = shop.post("jobs", {"kind": "update_store"})
    assert started.status_code == 202, started.text
    return shop.work(model or FakeModel())  # a model that must not be asked


def sections(shop: Shop, number: int) -> dict[str, Any]:
    [version] = shop.records("store_versions", {"number": number})
    [config] = shop.records("store_configs", {"_id": version["config_id"]})
    return {one["type"]: one for one in config["settings"]["home"]}


def test_an_older_store_gets_the_newest_pages(shop: Shop) -> None:
    """Store Builder itself improved, and the owner changed nothing."""
    created(shop)
    assert not view(shop)["improved"]

    async def change(**fields: Any) -> None:
        await shop.db["store_versions"].update_one({"number": 1}, {"$set": fields})

    async def made_earlier() -> None:
        await change(storefront_commit="0" * 40)

    async def with_a_design_that_no_longer_fits() -> None:
        await change(
            patch="--- a/src/styles/gone.css\n+++ b/src/styles/gone.css\n@@ -1 +1 @@\n-a\n+b\n"
        )

    shop.call(made_earlier)
    assert view(shop)["improved"] and not view(shop)["changed"]
    [first] = shop.records("store_versions")
    shop.call(with_a_design_that_no_longer_fits)
    assert not view(shop)["improved"]
    assert code(shop.post("jobs", {"kind": "update_store"})) == "store_up_to_date"

    async def with_its_own_design() -> None:
        await change(patch=first["patch"])

    shop.call(with_its_own_design)
    assert view(shop)["improved"]
    assert update(shop)["status"] == "succeeded"
    now = view(shop)
    assert now["version"] == 2 and not now["improved"]


def test_new_pictures_come_with_a_new_version(shop: Shop) -> None:
    first = created(shop)
    assert publish(shop, first)["status"] == "succeeded"
    assert not view(shop)["changed"] and view(shop)["version"] == 1
    assert code(shop.post("jobs", {"kind": "update_store"})) == "store_up_to_date"
    assert "banner" not in sections(shop, 1) and sections(shop, 1)["hero"]["image"] is None

    hero, banner = keep(shop, "hero"), keep(shop, "banner")
    assert view(shop)["changed"]
    job = update(shop)
    assert job["status"] == "succeeded", job
    assert [step["name"] for step in job["steps"]] == ["arrange_store", "check_store", "save_store"]
    after = sections(shop, 2)
    assert after["hero"]["image"]["id"] == hero["id"]
    assert after["banner"]["image"]["id"] == banner["id"]
    same = ("heading", "text", "product_ids")
    for kind, section in sections(shop, 1).items():  # nothing else was written again
        assert {key: after[kind][key] for key in same} == {key: section[key] for key in same}

    # Shoppers see the first version until the owner publishes the second one.
    now = view(shop)
    assert now["version"] == 2 and not now["changed"]
    assert published(shop)["live_version"] == 1 and own_store(shop)["status"] == "live"
    assert shoppers_see(shop) == 200
    [second] = shop.records("store_versions", {"number": 2})
    assert publish(shop, str(second["_id"]))["status"] == "succeeded"
    assert published(shop)["live_version"] == 2

    # Without the banner's picture, its section leaves the home page.
    shop.post(f"images/{banner['id']}/discard")
    assert view(shop)["changed"]
    assert update(shop)["status"] == "succeeded"
    assert "banner" not in sections(shop, 3)


def test_a_picture_that_a_version_shows_is_never_lost(shop: Shop) -> None:
    created(shop)
    first = keep(shop, "hero")
    assert update(shop)["status"] == "succeeded"
    shop.post(f"images/{first['id']}/discard")
    here = spot(shop, "hero")
    assert here["current"] is None and [i["id"] for i in here["earlier"]] == [first["id"]]
    assert file(shop, first).status_code == 200
    assert code(shop.post(f"images/{first['id']}/discard")) == "image_in_version"
    other = keep(shop, "hero")  # no version shows this one
    shop.post(f"images/{other['id']}/discard")
    assert file(shop, other).status_code == 404


def test_an_update_follows_the_brand_and_new_products(shop: Shop) -> None:
    created(shop)
    brand = shop.brand()
    fields = ("revision", "name", "tagline", "description", "voice", "colors", "font")
    edit = {**{key: brand[key] for key in fields if key in brand}, "name": "Night Wax"}
    saved = shop.client.patch(f"{shop.path}/brand", json=edit)
    if saved.status_code == 405:
        saved = shop.client.put(f"{shop.path}/brand", json=edit)
    assert saved.status_code == 200, saved.text
    assert view(shop)["needs"] == [] and not view(shop)["changed"]  # not approved yet
    shop.post("brand/approve", {"revision": shop.brand()["revision"]})
    assert view(shop)["changed"]
    assert update(shop)["status"] == "succeeded"
    [config] = shop.records("store_configs", {"revision": 2})
    assert config["settings"]["brand"]["name"] == "Night Wax"

    async def other_category() -> None:
        await shop.db["products"].update_many({}, {"$set": {"category": "Another"}})

    shop.call(other_category)
    assert view(shop)["changed"]
    # The old arrangement no longer fits, so the store is arranged again.
    assert update(shop, FakeModel(_arrange))["status"] == "succeeded"


def test_a_failed_update_changes_nothing(shop: Shop) -> None:
    assert code(shop.post("jobs", {"kind": "update_store"})) == "store_missing"
    created(shop)
    keep(shop, "hero")
    shop.sandboxes = FakeSandboxes({"nonsense": True})
    assert update(shop)["status"] == "failed"
    assert view(shop)["version"] == 1 and view(shop)["changed"]
    shop.sandboxes = FakeSandboxes()
    assert update(shop)["status"] == "succeeded"
    assert view(shop)["version"] == 2


def empty(shop: Shop) -> list[dict]:
    return [p for p in places(shop) if p["kind"] != "brand" and not p["current"] and not p["draft"]]


def test_all_missing_pictures_at_once(shop: Shop) -> None:
    assert code(shop.post("images/missing")) == "brand_missing"
    shop.make_products()
    kept = keep(shop, "hero")
    missing = len(empty(shop))
    shop.images = Watched()
    assert shop.post("images/missing").status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded"
    assert len(shop.images.asked) == missing and empty(shop) == []
    assert spot(shop, "hero")["current"]["id"] == kept["id"] and not spot(shop, "hero")["draft"]
    assert all(p["current"] is None for p in places(shop) if p["kind"] == "product")  # drafts only
    assert code(shop.post("images/missing")) == "no_images_missing"


def test_one_bad_picture_does_not_stop_the_others(shop: Shop) -> None:
    shop.make_products()
    missing = len(empty(shop))
    shop.images = Watched(ModelRefused("model_refused"))
    shop.post("images/missing")
    assert shop.work(StandInModel())["error"]["code"] == "some_images_missing"
    assert len(empty(shop)) == 1 and len(shop.images.asked) == missing

    # Work that was done before a restart is not repeated.
    job = shop.job()["id"]

    async def again() -> None:
        await shop.db["jobs"].update_one({"_id": UUID(job)}, {"$set": {"status": "queued"}})

    shop.call(again)
    shop.images = Watched()
    assert shop.work(StandInModel())["status"] == "succeeded"
    assert len(shop.images.asked) == 1 and empty(shop) == []


@pytest.mark.parametrize("problem", ["model_used_up", "model_access"])
def test_it_stops_when_no_other_picture_can_work(shop: Shop, problem: Any) -> None:
    shop.make_products()
    before = len(empty(shop))
    shop.images = Watched(ModelRefused(problem))
    shop.post("images/missing")
    failed = shop.work(StandInModel())["error"]["code"]
    assert failed == {"model_used_up": "image_used_up", "model_access": "image_access"}[problem]
    assert len(shop.images.asked) == 1 and len(empty(shop)) == before


def test_an_older_shape_can_still_be_changed(shop: Shop) -> None:
    shop.make_products()
    old = make(shop, "banner")
    shape = {"width": 1536, "height": 512}

    async def older() -> None:
        out = io.BytesIO()
        Image.linear_gradient("L").resize((1536, 512)).convert("RGB").save(out, "WEBP")
        change = {"$set": {**shape, "data": out.getvalue()}}
        await shop.db["store_images"].update_one({"_id": UUID(old["id"])}, change)

    shop.call(older)
    shop.post(f"images/{old['id']}/change", {"request": "Greener"})
    assert shop.work(StandInModel())["status"] == "succeeded"
    draft = spot(shop, "banner")["draft"]
    assert {key: draft[key] for key in shape} == shape


def test_a_banner_needs_its_picture(shop: Shop) -> None:
    shop.make_products()
    approve(shop)
    assert "banner" not in possible_sections(shop.records("products"), [])


def test_the_owner_chooses_the_language(shop: Shop, app: FastAPI) -> None:
    created(shop)

    def choose(**body: Any) -> Any:
        return shop.client.put(f"{shop.path}/store/settings", json=body)

    assert view(shop)["languages"] == ["en"] and not view(shop)["changed"]
    # Only words that a speaker has approved may be used.
    assert code(choose(language="so")) == "language_not_ready"
    app.state.settings.languages = "en,so"
    assert code(choose(language="en", listed=True)) == "only_real_stores"
    assert choose(language="fr").status_code == 422
    now = choose(language="so").json()
    assert now["language"] == "so" and now["changed"]  # shoppers see it after an update

    shop.sandboxes.page = lambda _: page(TEST_NOTICES["so"])
    assert update(shop)["status"] == "succeeded"
    [version] = shop.records("store_versions", {"number": 2})
    [config] = shop.records("store_configs", {"_id": version["config_id"]})
    settings = config["settings"]
    assert settings["language"] == "so" and settings["listed"] is False
    assert settings["pages"]["notices"] == [TEST_NOTICES["so"]]
    assert not view(shop)["changed"]


def test_a_product_shows_several_pictures(shop: Shop, client: TestClient) -> None:
    created(shop)
    [first, second, *_] = [str(one["_id"]) for one in shop.records("products")]

    def another(product: str) -> str:
        picture = make(shop, "product", product)
        assert shop.post(f"images/{picture['id']}/keep").status_code == 200
        return str(picture["id"])

    def show(*pictures: str, product: str = first) -> Any:
        body = {"pictures": list(pictures)}
        return shop.client.put(f"{shop.path}/images/more/{product}", json=body)

    def seen() -> tuple[str, list[str]]:
        [record] = shop.records("products", {"_id": UUID(first)})
        return record["image"]["ref"], [one["ref"] for one in record.get("pictures", [])]

    one, two, three = another(first), another(first), another(first)
    foreign = another(second)
    assert seen() == (three, [])
    assert show(two, one).status_code == 200
    assert seen() == (three, [two, one])
    assert spot(shop, "product", first)["more"] == [two, one]
    # The one in use, another product's, one that is there twice, and too many are refused.
    for wrong in ([three], [foreign], [one, one], [str(uuid4())]):
        assert code(show(*wrong)) == "image_changed"
    assert show(*[str(uuid4()) for _ in range(1_001)]).status_code == 422
    assert seen() == (three, [two, one])

    # A picture is never shown twice, and a deleted one is not shown at all.
    assert shop.post(f"images/{two}/keep").status_code == 200
    assert seen() == (two, [one])
    assert shop.post(f"images/{one}/discard").status_code == 200
    assert seen() == (two, [])
    assert show(three).status_code == 200
    [store] = shop.records("stores")
    slug = shop.records("products", {"_id": UUID(first)})[0]["slug"]

    async def open_it() -> None:
        await shop.db["stores"].update_one({}, {"$set": {"public_access": True}})

    shop.call(open_it)
    path = f"/storefront/v1/stores/{store['public_id']}/products/{slug}"
    public = client.get(path).json()
    assert [one["ref"] for one in public["pictures"]] == [three]
