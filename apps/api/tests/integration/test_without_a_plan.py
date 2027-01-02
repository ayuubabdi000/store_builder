"""Without a running plan nothing costs the operator anything, and nothing is lost (008, US2)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI

from store_builder.core.database import Database
from store_builder.core.errors import AppError
from store_builder.credits.prices import EACH_PICTURE, WITHOUT_PLAN, price_of
from store_builder.jobs.registry import KINDS
from store_builder.usage.limits import Needs
from tests.crediting import begin, give_plan, left, switch_on
from tests.fakes.coding_model import FakeModel, plan
from tests.filled import PASSWORD
from tests.integration.test_deployments import created, deploy, publish, shoppers_see, view
from tests.integration.test_helpers import join
from tests.integration.test_operator import OP, boss, inside, secret
from tests.integration.test_own_photos import photo
from tests.integration.test_own_way import Own, goods, make_store
from tests.integration.test_table import file
from tests.shop import API, BRIEF, Shop

OWN = {"name": "Morning candle", "description": "Made at home.", "category": "Candles",
       "price_minor": 1250}  # fmt: skip


@pytest.fixture(autouse=True)
def limits(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits = "on"
    yield
    app.state.settings.owner_limits = "off"


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def account_of(shop: Shop) -> UUID:
    async def go() -> UUID:
        [user] = await shop.db["users"].find({"email": "owner@example.com"}).to_list()
        found: UUID = user["_id"]
        return found

    found: UUID = shop.call(go)
    return found


def ended(shop: Shop, ago: timedelta = timedelta(seconds=1)) -> None:
    """The paid time is over."""

    who = account_of(shop)

    async def go() -> None:
        change = {"plan.paid_until": datetime.now(UTC) - ago}
        await shop.db["users"].update_one({"_id": who}, {"$set": change})

    shop.call(go)


def jobs(shop: Shop) -> int:
    return len(shop.records("jobs"))


@pytest.mark.parametrize("had_plan", ["never", "over", "stopped"])
@pytest.mark.parametrize("kind", sorted(KINDS))
async def test_every_kind_of_work(app_db: Database, kind: str, had_plan: str) -> None:
    """A new kind of work is in this test by itself, because it goes through the whole list."""
    who = uuid4()
    await app_db["users"].insert_one(
        {"_id": who, "email": "a@example.com", "password_hash": "x" * 20,
         "created_at": datetime.now(UTC)}
    )  # fmt: skip
    await switch_on(app_db)
    if had_plan != "never":
        await give_plan(app_db, who, days=-1 if had_plan == "over" else 5)
        await app_db["users"].update_one(
            {"_id": who}, {"$set": {"plan.stopped": had_plan == "stopped"}}
        )
    had = await left(app_db, who)
    pictures = 2 if kind in EACH_PICTURE else 0
    needs = Needs(pictures=pictures) if pictures else None
    price = price_of(kind, pictures)
    if kind in WITHOUT_PLAN:
        await begin(app_db, who, kind=kind, agreed=None, needs=needs)
        return
    for agreed in (price, None):  # also when the button had no price
        with pytest.raises(AppError) as found:
            await begin(app_db, who, kind=kind, agreed=agreed, needs=needs)
        assert found.value.body.code == "no_plan"
    assert await app_db["jobs"].count_documents({}) == 0 and await left(app_db, who) == had


@pytest.mark.parametrize("kind", ["edit_store", "publish_store"])
async def test_the_plan_ends_in_this_moment(app_db: Database, kind: str) -> None:
    """The request began with a running plan. What counts is the moment in which work is saved."""
    who = uuid4()
    await switch_on(app_db)
    await app_db["users"].insert_one(
        {"_id": who, "email": "a@example.com", "password_hash": "x" * 20,
         "created_at": datetime.now(UTC)}
    )  # fmt: skip
    await give_plan(app_db, who, days=-1)
    with pytest.raises(AppError) as found:
        await begin(app_db, who, kind=kind, agreed=price_of(kind), runs=True)
    assert found.value.body.code == "no_plan" and await left(app_db, who) == 300


def test_only_work_without_ai_needs_no_plan() -> None:
    assert WITHOUT_PLAN == {"use_supplier_photo", "make_own_store"}


def test_who_sells_already_makes_a_store_and_cannot_publish_it(shop: Shop) -> None:
    """By fixed rules, so it costs the operator no AI. Going online still needs a plan (012)."""
    shop.call(switch_on, shop.db)
    own = Own(shop)
    assert own.save().status_code == 200
    goods(own, "Red Dress")
    make_store(own)
    assert own.read("own")["needs_plan"]
    [version] = own.read("versions")
    assert code(own.client.post(f"{own.path}/versions/{version['id']}/deploy")) == "no_plan"


def test_photos_become_products_without_a_business_plan_too(shop: Shop) -> None:
    """In a store that began with an idea, whose owner has no paid plan yet."""
    shop.call(switch_on, shop.db)
    shop.post("own/photos-allowed")
    sent = shop.client.post(f"{shop.path}/photo-drafts?id={uuid4()}&at=1", content=photo())
    assert sent.status_code == 201, sent.text
    seen = shop.client.get(f"{shop.path}/photo-drafts").json()
    assert (seen["currency"], len(seen["drafts"])) == (BRIEF["currency"], 1)
    body = {"revision": 1, "name": "Candle", "price_minor": 500}
    shop.client.patch(f"{shop.path}/photo-drafts/{seen['drafts'][0]['id']}", json=body)
    [product] = shop.post("photo-drafts/finish").json()["products"]
    assert (product["currency"], product["category"]) == (BRIEF["currency"], BRIEF["category"])


def test_a_new_account_prepares_everything_by_hand(shop: Shop) -> None:
    shop.call(switch_on, shop.db)
    shop.submit()
    assert code(shop.post("jobs", {"kind": "create_store"})) == "no_plan"
    seen = shop.client.get(f"{shop.path}/prices").json()
    assert (seen["on"], seen["runs"], seen["left"]) == (True, False, 0)

    # Products by hand need no business plan, which only the AI can make. What was said already is
    # not asked again.
    steps = shop.client.get(f"{shop.path}/steps").json()["steps"]
    assert next(one["state"] for one in steps if one["id"] == "products") == "open"
    [kind] = shop.catalog()["categories"]
    assert kind["name"] == BRIEF["category"] and kind["planned"] == 0
    made = shop.post("products", OWN)
    assert made.status_code == 201, made.text
    [product] = made.json()["products"]
    # The currency comes from the business idea.
    assert product["currency"] == "KES" and made.json()["plan_confirmed"] is False
    changed = {**OWN, "price_minor": 1300, "revision": product["revision"]}
    assert shop.client.patch(f"{shop.path}/products/{product['id']}", json=changed).is_success
    table = file([], ["1", "Evening candle", "9"])
    looked = shop.client.post(f"{shop.path}/products/table/look", content=table)
    assert looked.status_code == 200, looked.text
    saved = shop.client.post(
        f"{shop.path}/products/table",
        params={"mark": looked.json()["mark"], "known": "change"},
        content=table,
    )
    assert saved.is_success, saved.text
    version = shop.catalog()["version"]
    assert shop.post("catalog/approve", {"version": version}).json()["approved"]
    assert jobs(shop) == 0


def test_products_by_hand_stay_when_the_ai_begins(shop: Shop) -> None:
    shop.call(switch_on, shop.db)
    assert shop.post("products", OWN).status_code == 201
    shop.call(give_plan, shop.db, account_of(shop))
    shop.client.headers["X-Credits"] = "15"
    names = [one["name"] for one in shop.make_products()["products"]]
    assert OWN["name"] in names and len(names) > 1


def test_before_the_day_products_still_wait_for_the_plan(shop: Shop) -> None:
    assert code(shop.post("products", OWN)) == "plan_not_confirmed"


def test_publishing(app: FastAPI, shop: Shop) -> None:
    version = created(shop)
    shop.call(switch_on, shop.db)
    assert code(deploy(shop, version)) == "no_plan"
    assert view(shop)["deployments"] == []
    shop.call(give_plan, shop.db, account_of(shop))
    assert publish(shop, version)["status"] == "succeeded"  # free, and without any price
    assert shoppers_see(shop) == 200

    # In the 14 days after the end it stays online. Going online again would be a new beginning.
    ended(shop)
    assert shoppers_see(shop) == 200
    assert shop.post("offline").status_code == 200
    refused = shop.post("online")
    assert refused.status_code == 409 and code(refused) == "no_plan"
    shop.call(give_plan, shop.db, account_of(shop))
    assert shop.post("online").status_code == 200


def test_everything_else_goes_on(app: FastAPI, shop: Shop) -> None:
    """After the end of a plan: work by hand, reading, downloading, and leaving."""
    created(shop)
    shop.call(switch_on, shop.db)
    shop.call(give_plan, shop.db, account_of(shop))
    ended(shop, timedelta(days=3))
    client = shop.client
    [product, *_] = shop.catalog()["products"]
    by_hand = {
        "name": "Other name", "description": "New words.", "category": product["category"],
        "price_minor": 999, "revision": product["revision"],
    }  # fmt: skip
    changed = client.patch(f"{shop.path}/products/{product['id']}", json=by_hand)
    assert changed.is_success, changed.text
    assert shop.post("products", OWN).status_code == 201
    pages = (
        "orders", "overview?zone=UTC", "customers", "stock", "receipts?month=2026-12&zone=UTC",
        "versions", "brand", "images", "selling", "deployments", "jobs", "prices",
    )  # fmt: skip
    for path in pages:
        assert client.get(f"{shop.path}/{path}").status_code == 200, path
    for path in ("account", "account/plan", "account/credits", "notes"):
        assert client.get(f"{API}/{path}").status_code == 200, path
    assert client.post(f"{API}/account/download", json={"password": PASSWORD}).status_code == 200
    assert client.post(f"{API}/account/deletion", json={"password": PASSWORD}).status_code == 200


def test_work_that_began_is_finished(shop: Shop) -> None:
    """Also if the paid time ends in the middle of it."""
    shop.call(switch_on, shop.db)
    shop.call(give_plan, shop.db, account_of(shop))
    shop.submit()
    started = shop.client.post(
        f"{shop.path}/jobs", json={"kind": "create_store"}, headers={"X-Credits": "15"}
    )
    assert started.status_code == 202
    ended(shop)
    job = shop.work(FakeModel(plan()))
    assert job["status"] == "waiting_for_approval"
    stopped = shop.post(f"jobs/{job['id']}/cancel")
    assert stopped.status_code == 200


def test_a_helper_is_sent_to_the_owner(app: FastAPI, shop: Shop) -> None:
    created(shop)
    helper = join(app, shop, products=True)
    shop.call(switch_on, shop.db)
    product = shop.catalog()["products"][0]["id"]
    body = {"kind": "product", "product_id": product, "request": ""}
    refused = helper.post(f"{shop.path}/images", json=body)
    assert code(refused) == "no_plan"
    assert "owner" in refused.json()["error"]["next_action"]


def test_the_operator_needs_no_plan(app: FastAPI, shop: Shop) -> None:
    settings = app.state.settings
    before, settings.operator_account = settings.operator_account, "owner@example.com"
    try:
        shop.call(switch_on, shop.db)
        shop.submit()
        assert shop.start()["status"] == "queued"
    finally:
        settings.operator_account = before


def test_a_new_account_has_no_credits(shop: Shop) -> None:
    shop.call(switch_on, shop.db)
    seen = shop.client.get(f"{API}/account/credits").json()
    assert (seen["on"], seen["runs"], seen["left"], seen["changes"]) == (True, False, 0, [])
    mine = shop.client.get(f"{API}/account/plan").json()
    assert mine["state"] == "none" and mine["credits_on"] is True


def test_there_is_no_free_plan(inside: Any) -> None:
    free = {"name": "Try it", "free_days": 30, "stores": 3, "online": 1, "ai": 5, "searches": 5,
            "pictures": 5}  # fmt: skip
    assert inside.post(f"{OP}/plans", free).status_code == 422


def test_a_plan_says_how_many_credits_it_has(inside: Any) -> None:
    paid = {"name": "Small", "price_minor": 999, "currency": "USD", "months": 1, "stores": 3,
            "online": 1, "ai": 30, "searches": 100, "pictures": 60}  # fmt: skip
    assert inside.post(f"{OP}/plans", {**paid, "credits": -1}).status_code == 422
    made = inside.post(f"{OP}/plans", {**paid, "credits": 300})
    assert made.status_code == 201
    [one] = made.json()["plans"]
    assert one["credits"] == 300
    # Taken away again, as before credits were known.
    changed = inside.client.put(f"{OP}/plans/{one['id']}", json=paid)
    assert "credits" not in changed.json()["plans"][0]
    assert inside.client.put(f"{OP}/plans/{one['id']}", json={**paid, "credits": 300}).is_success
    said = inside.client.put(f"{OP}/how-to-pay", json={"text": "Mobile money 0000, to Boss"})
    assert said.is_success
    [offer] = inside.client.get(f"{API}/account/plan").json()["offers"]
    assert offer["credits"] == 300
