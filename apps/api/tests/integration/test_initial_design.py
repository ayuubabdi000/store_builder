"""A new store gets its own design, or keeps the standard one (FR-049, AX-04, AX-07)."""

from typing import Any

import pytest

from store_builder.models_gateway.coding import ModelRefused
from store_builder.models_gateway.stand_in import _arrange
from tests.fakes.coding_model import FakeModel
from tests.fakes.sandbox import NOTICE, page
from tests.integration.test_changes import DESIGN, STYLES, change, changes, code, model, source
from tests.integration.test_provisioning import build, own_store, ready, view
from tests.shop import Shop


def designer(*codes: Any, design: Any = DESIGN) -> FakeModel:
    return FakeModel(_arrange, design=[design], code=list(codes or [code()]))


def test_a_new_store_gets_its_own_design(shop: Shop) -> None:
    ready(shop)
    asked = designer()
    assert build(shop, asked)["status"] == "succeeded"
    [sent] = asked.sent("design")
    assert sent["request"] == "" and sent["brand"]["colors"]["primary"] == "#7a4a00"
    [version] = shop.records("store_versions")
    assert STYLES in version["patch"] and view(shop)["own_design"]
    assert b".button { border-radius: 0; }" in source(shop)[STYLES]
    [record] = shop.records("change_requests")
    assert record["status"] == "accepted"
    assert changes(shop) == []  # the owner did not ask for it


@pytest.mark.parametrize("problem", ["pages", "protected", "refused", "design", "nothing"])
def test_a_failed_design_keeps_the_standard_one(shop: Shop, problem: str) -> None:
    ready(shop)
    asked = {
        "pages": designer(),
        "protected": designer(code({"package.json": "{}"})),
        "refused": designer(ModelRefused("model_refused")),
        "design": designer(design={"refusal": "No."}),
        "nothing": designer(code({}, unmet_checks=["No."])),
    }[problem]
    if problem == "pages":
        shop.sandboxes.page = lambda _: page(NOTICE, 500)
    job = build(shop, asked)
    assert job["status"] == "succeeded", job
    [version] = shop.records("store_versions")
    assert version["patch"] == "" and not view(shop)["own_design"]
    assert own_store(shop)["status"] == "provisioned"
    # It passed the ordinary checks, so it can be published.
    [shown] = shop.client.get(f"{shop.path}/versions").json()
    assert shown["checks"] == ["types", "build"]


def test_an_update_keeps_the_design(shop: Shop) -> None:
    ready(shop)
    build(shop, designer())
    shop.sandboxes.page = lambda _: page(NOTICE)
    shop.post("jobs", {"kind": "edit_store", "request": "Add a line"})
    shop.work(model(code({"src/components/Line.tsx": "export const a = 1;"})))
    assert shop.post(f"changes/{change(shop)['id']}/accept").status_code == 200
    brand = shop.brand()
    edited = {
        key: brand[key]
        for key in ("revision", "name", "tagline", "description", "voice", "colors", "font")
    }
    saved = shop.client.put(
        f"{shop.path}/brand",
        json={**edited, "tagline": "A new line"},
    )
    assert saved.status_code == 200, saved.text
    shop.post("brand/approve", {"revision": saved.json()["revision"]})
    assert view(shop)["changed"]
    shop.post("jobs", {"kind": "update_store"})
    assert shop.work(FakeModel(_arrange))["status"] == "succeeded"
    files = source(shop)
    assert view(shop)["version"] == 3 and view(shop)["own_design"]
    assert b".button { border-radius: 0; }" in files[STYLES] and "src/components/Line.tsx" in files
