"""The menu's nine steps: each rule of data-model.md, and who may read them (FR-105 to FR-109)."""

from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import ORIGIN
from tests.integration.test_changes import ask, change, code, decide, model
from tests.integration.test_deployments import publish
from tests.integration.test_images import make, places
from tests.integration.test_provisioning import build
from tests.integration.test_storefront_api import approve
from tests.shop import API, BRIEF, Shop

ORDER = ["brief", "plan", "brand", "products", "pictures", "store", "change", "publish", "orders"]
ALL = [*ORDER, "stock"]


def steps(shop: Shop) -> dict[str, str]:
    """Each step's state, followed by its number if it has one."""
    answer = shop.client.get(f"{shop.path}/steps")
    assert answer.status_code == 200, answer.text
    found = answer.json()["steps"]
    assert [one["id"] for one in found] == ALL
    return {
        one["id"]: one["state"] + ("" if one["count"] is None else f" {one['count']}")
        for one in found
        if one["id"] != "stock"  # test_stock.py looks at it
    }


def name(shop: Shop) -> str:
    return str(shop.client.get(f"{shop.path}/steps").json()["name"])


def test_a_new_store_starts_with_its_brief(shop: Shop) -> None:
    changed = {**BRIEF, "description": "Hand-poured candles made from soy wax."}
    assert shop.client.put(f"{shop.path}/brief", json=changed).status_code == 200
    assert steps(shop) == {**dict.fromkeys(ORDER, "locked"), "brief": "waiting"}
    assert name(shop) == "Shop"
    shop.submit()
    assert steps(shop) == {**dict.fromkeys(ORDER, "locked"), "brief": "done", "plan": "waiting"}


def test_each_step_opens_the_next_one(shop: Shop) -> None:
    shop.confirm_plan()
    now = steps(shop)
    assert (now["plan"], now["brand"], now["products"]) == ("done", "waiting", "waiting")
    assert (now["pictures"], now["store"]) == ("locked", "locked")


def test_the_whole_way_to_an_order(shop: Shop) -> None:
    shop.make_products()
    now = steps(shop)
    assert (now["brand"], now["products"], now["pictures"]) == ("waiting", "waiting", "open")
    assert (now["store"], now["publish"]) == ("locked", "locked")
    assert name(shop) == shop.brand()["name"] != "Shop"

    approve(shop)
    now = steps(shop)
    assert (now["brand"], now["products"], now["store"]) == ("done", "done", "waiting")
    assert (now["change"], now["publish"], now["orders"]) == ("locked", "locked", "locked")

    assert build(shop)["status"] == "succeeded"
    now = steps(shop)
    assert (now["store"], now["change"]) == ("done", "open")
    assert (now["publish"], now["orders"]) == ("waiting", "locked")

    [version] = shop.records("store_versions")
    publish(shop, str(version["_id"]))
    now = steps(shop)
    assert (now["publish"], now["orders"]) == ("done", "open")


def test_products_say_how_many_answers_are_missing(shop: Shop) -> None:
    [first, *_] = shop.make_products()["products"]

    async def ask_for_size() -> None:
        await shop.db["products"].update_one({"name": first["name"]}, {"$set": {"needs": ["size"]}})

    shop.call(ask_for_size)
    assert len(shop.catalog()["questions"]) == 1
    assert steps(shop)["products"] == "waiting 1"


def test_an_edited_brand_waits_again_and_the_store_offers_an_update(shop: Shop) -> None:
    shop.make_products()
    approve(shop)
    build(shop)
    brand = shop.brand()
    fields = ("name", "tagline", "description", "voice", "colors", "font")
    body = {**{key: brand[key] for key in fields}, "revision": brand["revision"], "name": "Wax"}
    saved = shop.client.put(f"{shop.path}/brand", json=body)
    assert saved.status_code == 200, saved.text
    now = steps(shop)
    assert (now["brand"], now["store"]) == ("waiting", "done")  # the approved brand still counts
    approved = shop.post("brand/approve", {"revision": saved.json()["revision"]})
    assert approved.status_code == 200, approved.text
    now = steps(shop)
    assert (now["brand"], now["store"]) == ("done", "waiting")


def test_a_new_picture_waits_for_a_decision(shop: Shop) -> None:
    shop.make_products()
    make(shop)
    assert steps(shop)["pictures"] == "waiting 1"
    [draft] = [place["draft"] for place in places(shop) if place["draft"]]
    assert shop.post(f"images/{draft['id']}/keep").status_code == 200
    assert steps(shop)["pictures"] == "open"


def test_a_change_waits_until_it_is_decided(shop: Shop) -> None:
    shop.make_products()
    approve(shop)
    build(shop)
    ask(shop, model(code()))
    assert change(shop)["status"] == "ready"
    assert steps(shop)["change"] == "waiting 1"
    assert decide(shop, "accept").status_code == 200
    now = steps(shop)
    assert (now["change"], now["publish"]) == ("open", "waiting")


def test_an_accepted_change_is_not_online_yet(shop: Shop) -> None:
    shop.make_products()
    approve(shop)
    build(shop)
    [version] = shop.records("store_versions")
    publish(shop, str(version["_id"]))
    ask(shop, model(code()))
    assert decide(shop, "accept").status_code == 200
    now = steps(shop)
    assert (now["publish"], now["orders"]) == ("waiting", "open")


def test_only_its_owner_can_read_them(
    app: FastAPI, client: TestClient, shop: Shop, checkpoints: Any
) -> None:
    unknown = f"{API}/workspaces/{uuid4()}/steps"
    assert client.get(unknown).status_code == 404
    other = TestClient(app, headers={"Origin": ORIGIN})
    other.portal = client.portal
    assert other.get(f"{shop.path}/steps").status_code == 401
    Shop(app, other, checkpoints, "other@example.com")
    assert other.get(f"{shop.path}/steps").status_code == 404


def test_the_answer_holds_no_private_text(shop: Shop) -> None:
    product = shop.make_products()["products"][0]
    answer = shop.client.get(f"{shop.path}/steps")
    assert set(answer.json()) == {"name", "steps"}
    assert product["name"] not in answer.text
