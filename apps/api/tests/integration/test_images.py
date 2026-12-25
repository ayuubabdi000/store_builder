"""Creating, changing, keeping, and discarding store pictures (FR-042, FR-043, FR-047)."""

import io
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.images import StandInImageModel
from store_builder.models_gateway.stand_in import StandInModel
from tests.conftest import ORIGIN
from tests.shop import Shop


class Watched(StandInImageModel):
    """Remembers what it was asked, and can fail first."""

    def __init__(self, *problems: Any) -> None:
        self.problems, self.asked = list(problems), []

    async def create(self, job_id: str, prompt: str, *rest: Any) -> bytes:
        return await self._next(prompt, super().create(job_id, prompt, *rest))

    async def edit(self, job_id: str, image: bytes, instruction: str, *rest: Any) -> bytes:
        return await self._next(instruction, super().edit(job_id, image, instruction, *rest))

    async def _next(self, words: str, work: Any) -> bytes:
        self.asked.append(words)
        if self.problems:
            work.close()
            problem = self.problems.pop(0)
            if isinstance(problem, Exception):
                raise problem
            return bytes(problem)
        return bytes(await work)


def places(shop: Shop) -> list[dict]:
    return shop.client.get(f"{shop.path}/images").json()["places"]


def spot(shop: Shop, kind: str, product_id: str | None = None) -> dict:
    return next(p for p in places(shop) if (p["kind"], p["product_id"]) == (kind, product_id))


def make(shop: Shop, kind: str = "hero", product_id: str | None = None, request: str = "") -> dict:
    body = {"kind": kind, "product_id": product_id, "request": request}
    started = shop.post("images", body)
    assert started.status_code == 202, started.text
    assert shop.work(StandInModel())["status"] == "succeeded", shop.job()
    return spot(shop, kind, product_id)["draft"]


def file(shop: Shop, image: dict) -> Any:
    return shop.client.get(f"{shop.path}/images/{image['id']}/file")


def code(response: Any) -> str:
    return response.json()["error"]["code"]


def supplier_jpeg() -> bytes:
    out = io.BytesIO()
    Image.linear_gradient("L").resize((600, 800)).save(out, "JPEG")
    return out.getvalue()


@pytest.mark.parametrize("kind", ["brand", "hero", "banner"])
def test_each_kind_is_created_changed_kept_and_discarded(shop: Shop, kind: str) -> None:
    shop.make_products()
    shop.images = Watched()
    first = make(shop, kind, request="With warm light")
    assert "With warm light" in shop.images.asked[0]
    assert spot(shop, kind)["current"] is None  # a new picture is only a draft
    answer = file(shop, first)
    assert answer.headers["content-type"] == "image/webp"
    with Image.open(io.BytesIO(answer.content)) as image:
        assert image.size == (first["width"], first["height"])
    kept = shop.post(f"images/{first['id']}/keep")
    assert kept.status_code == 200
    assert spot(shop, kind)["current"]["id"] == first["id"]

    assert shop.post(f"images/{first['id']}/change", {"request": "Greener"}).status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded"
    assert shop.images.asked[-1].startswith("Greener")
    here = spot(shop, kind)
    second = here["draft"]
    assert here["current"]["id"] == first["id"] and second["id"] != first["id"]
    shop.post(f"images/{second['id']}/discard")
    here = spot(shop, kind)
    assert here["draft"] is None and here["current"]["id"] == first["id"]
    assert file(shop, second).status_code == 404
    [gone] = shop.records("store_images", {"status": "discarded"})
    assert "data" not in gone


def test_a_kept_product_picture_is_used_by_the_product(shop: Shop) -> None:
    catalog = shop.make_products()
    product = catalog["products"][0]
    assert product["image_id"] is None
    draft = make(shop, "product", product["id"])
    assert shop.catalog()["products"][0]["image_id"] is None
    assert draft["is_example"] and draft["alt"] == product["name"]
    for _ in range(2):  # a second click changes nothing
        assert shop.post(f"images/{draft['id']}/keep").status_code == 200
    shown = shop.catalog()["products"][0]
    assert shown["image_id"] == draft["id"]
    assert len(shop.records("events", {"details.subject_type": "image"})) == 1

    fields = ("name", "description", "category", "price_minor", "revision")
    edit = {**{key: shown[key] for key in fields}, "name": "Renamed"}
    saved = shop.client.patch(f"{shop.path}/products/{product['id']}", json=edit)
    assert saved.json()["products"][0]["image_id"] == draft["id"]  # an edit keeps the picture

    newer = make(shop, "product", product["id"])
    shop.post(f"images/{newer['id']}/keep")
    here = spot(shop, "product", product["id"])
    assert (here["current"]["id"], [i["id"] for i in here["earlier"]]) == (
        newer["id"],
        [draft["id"]],
    )
    shop.post(f"images/{draft['id']}/keep")  # the earlier one again
    assert spot(shop, "product", product["id"])["current"]["id"] == draft["id"]
    shop.post(f"images/{draft['id']}/discard")
    assert spot(shop, "product", product["id"])["current"] is None
    assert shop.catalog()["products"][0]["image_id"] is None  # the placeholder again
    assert shop.records("products", {"_id": UUID(product["id"])})[0]["image"]["ref"] == "home"


def test_a_new_draft_replaces_the_old_draft(shop: Shop) -> None:
    shop.make_products()
    first, second = make(shop), make(shop)
    assert first["id"] != second["id"] and file(shop, first).status_code == 404


@pytest.mark.parametrize(
    ("problems", "failure", "attempts"),
    [
        ([ModelUnavailable("off")] * 3, "image_unavailable", 3),
        ([b"not a picture"] * 3, "image_unusable", 3),
        ([ModelRefused("model_access")], "image_access", 1),
        ([ModelRefused("model_refused")], "image_refused", 1),
        ([ModelRefused("model_used_up")], "image_used_up", 1),
        ([ModelUnavailable("off"), b"broken"], None, 3),
    ],
)
def test_problems_are_retried_and_change_nothing(
    shop: Shop, problems: list[Any], failure: str | None, attempts: int
) -> None:
    shop.make_products()
    before = make(shop)
    shop.post(f"images/{before['id']}/keep")
    shop.images = Watched(*problems)
    shop.post("images", {"kind": "hero"})
    done = shop.work(StandInModel())
    assert len(shop.images.asked) == attempts
    assert (done["error"] or {}).get("code") == failure
    here = spot(shop, "hero")
    assert here["current"]["id"] == before["id"]
    assert (here["draft"] is None) == (failure is not None)


def test_a_store_goes_on_while_pictures_are_off(shop: Shop) -> None:
    shop.app.state.settings = shop.app.state.settings.model_copy(
        update={"image_model_provider": "off"}
    )
    shop.images = None
    version = shop.make_products()["version"]
    assert not shop.client.get(f"{shop.path}/images").json()["available"]
    assert code(shop.post("images", {"kind": "hero"})) == "images_off"
    assert shop.post("catalog/approve", {"version": version}).json()["approved"]
    assert all(p["image"]["kind"] == "placeholder" for p in shop.records("products"))


def test_work_done_before_a_restart_is_not_repeated(shop: Shop) -> None:
    shop.make_products()
    draft = make(shop)
    job = shop.job()["id"]

    async def again() -> None:
        await shop.db["jobs"].update_one({"_id": UUID(job)}, {"$set": {"status": "queued"}})

    shop.call(again)
    shop.images = Watched()
    assert shop.work(StandInModel())["status"] == "succeeded"
    assert shop.images.asked == [] and spot(shop, "hero")["draft"] == draft
    usage = shop.records("jobs", {"_id": UUID(job)})[0]["usage"]
    assert usage["images"] == 1 and usage["image_model"] == "stand_in"


def test_a_suppliers_photo_needs_permission_and_stops_with_it(shop: Shop) -> None:
    product = shop.make_products()["products"][0]
    body = {"product_id": product["id"]}
    assert shop.post("images/supplier-photo", body).status_code == 404  # it has none

    async def add() -> None:
        address = {"$set": {"photo_url": "https://s.alicdn.com/a.jpg"}}
        await shop.db["product_sources"].update_one({"product_id": UUID(product["id"])}, address)

    shop.call(add)
    assert code(shop.post("images/supplier-photo", body)) == "photo_rights"
    rights = f"products/{product['id']}/photo-rights"
    shop.post(rights, {"confirmed": True})
    assert spot(shop, "product", product["id"])["supplier_photo"]

    assert shop.post("images/supplier-photo", body).status_code == 202
    assert shop.work(StandInModel())["error"]["code"] == "photo_gone"
    shop.supplier_photo = supplier_jpeg()
    shop.post("images/supplier-photo", body)
    assert shop.work(StandInModel())["status"] == "succeeded"
    copy = spot(shop, "product", product["id"])["draft"]
    assert copy["from_supplier"] and not copy["is_example"]
    shop.post(f"images/{copy['id']}/keep")
    shop.post(f"images/{copy['id']}/change", {"request": "White background"})
    shop.work(StandInModel())
    changed = spot(shop, "product", product["id"])["draft"]
    assert changed["from_supplier"]

    shop.post(rights, {"confirmed": False})
    here = spot(shop, "product", product["id"])
    assert here["current"] is here["draft"] is None and not here["supplier_photo"]
    assert shop.catalog()["products"][0]["image_id"] is None
    assert file(shop, copy).status_code == file(shop, changed).status_code == 404


def test_requests_that_make_no_sense(shop: Shop) -> None:
    assert code(shop.post("images", {"kind": "hero"})) == "brand_missing"
    product = shop.make_products()["products"][0]
    assert code(shop.post("images", {"kind": "product"})) == "image_place_unclear"
    mixed = {"kind": "hero", "product_id": product["id"]}
    assert code(shop.post("images", mixed)) == "image_place_unclear"
    assert shop.post("images", {"kind": "logo"}).status_code == 422
    nobody = {"kind": "product", "product_id": "00000000-0000-0000-0000-000000000000"}
    assert shop.post("images", nobody).status_code == 404
    draft = make(shop)
    assert shop.post(f"images/{draft['id']}/change", {"request": " "}).status_code == 422
    for kind in ("create_image", "change_image", "use_supplier_photo"):
        assert code(shop.post("jobs", {"kind": kind})) == "unknown_job"
    for hidden in ("x", "00000000-0000-0000-0000-000000000000"):
        assert shop.post(f"images/{hidden}/keep").status_code == 404


def test_who_can_see_a_picture(shop: Shop, app: FastAPI, checkpoints: Any) -> None:
    product = shop.make_products()["products"][0]
    hero, draft = make(shop), make(shop, "banner")
    shop.post(f"images/{hero['id']}/keep")
    photo = make(shop, "product", product["id"])
    shop.post(f"images/{photo['id']}/keep")

    visitor = TestClient(app, headers={"Origin": ORIGIN})
    visitor.portal = shop.client.portal
    [store] = shop.records("stores")

    def public(image: dict) -> Any:
        return visitor.get(f"/storefront/v1/stores/{store['public_id']}/images/{image['id']}")

    assert file(shop, draft).status_code == 200
    assert visitor.get(f"{shop.path}/images/{hero['id']}/file").status_code == 401
    assert public(hero).status_code == 404  # the store is not open yet

    async def open_store() -> None:
        await shop.db["stores"].update_one({}, {"$set": {"public_access": True}})

    shop.call(open_store)
    assert public(hero).status_code == 200
    assert public(hero).headers["x-content-type-options"] == "nosniff"
    assert public(draft).status_code == 404
    assert public(photo).status_code == 404  # its product is not approved
    shop.post("catalog/approve", {"version": shop.catalog()["version"]})
    assert public(photo).status_code == 200
    shop.post(f"images/{hero['id']}/discard")
    assert public(hero).status_code == 404

    other = Shop(app, visitor, checkpoints, "other@example.com")
    for path in (shop.path, other.path):
        assert visitor.get(f"{path}/images/{draft['id']}/file").status_code == 404
        for act in ("keep", "discard"):
            assert visitor.post(f"{path}/images/{draft['id']}/{act}").status_code == 404
        change = visitor.post(f"{path}/images/{draft['id']}/change", json={"request": "Greener"})
        assert change.status_code == 404
