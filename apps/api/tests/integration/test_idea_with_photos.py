"""Photos beside a business idea: free at first, and then the products of the store."""

from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI

from store_builder.core.database import LeavingData
from store_builder.models_gateway.stand_in import StandInModel
from store_builder.own import photos
from tests.crediting import give_plan, switch_on
from tests.integration.test_deployments import created, publish
from tests.integration.test_own_photos import photo
from tests.integration.test_provisioning import approve, build
from tests.integration.test_without_a_plan import account_of, code
from tests.shop import API, BRIEF, Shop

PRICE = {"X-Credits": "15"}


@pytest.fixture(autouse=True)
def with_limits(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits = "on"
    yield
    app.state.settings.owner_limits = "off"


def bring(shop: Shop, count: int, first: int = 1) -> list[Any]:
    shop.post("own/photos-allowed")
    return [
        shop.client.post(
            f"{shop.path}/photo-drafts?id={uuid4()}&at={number}", content=photo(number)
        )
        for number in range(first, first + count)
    ]


def start(shop: Shop) -> Any:
    return shop.client.post(f"{shop.path}/jobs", json={"kind": "create_store"}, headers=PRICE)


def idea(shop: Shop) -> Any:
    return shop.client.get(f"{API}/account/plan").json()["idea"]


def drafts(shop: Shop) -> Any:
    return shop.client.get(f"{shop.path}/photo-drafts").json()


def write(shop: Shop) -> None:
    shop.client.put(f"{shop.path}/brief", json={**BRIEF, "currency": "USD"})
    shop.submit()


def test_a_few_photos_are_free_and_then_a_plan_is_needed(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(photos, "FREE", 2)
    assert drafts(shop)["free"] is False  # until the day comes, nothing needs a plan
    shop.call(switch_on, shop.db)
    assert (drafts(shop)["free"], drafts(shop)["left"]) == (True, 2)
    assert [one.status_code for one in bring(shop, 2)] == [201, 201]
    [refused] = bring(shop, 1, first=3)
    assert refused.status_code == 409 and code(refused) == "photos_need_plan"
    assert drafts(shop)["left"] == 0 and len(drafts(shop)["drafts"]) == 2
    shop.call(give_plan, shop.db, account_of(shop))
    assert drafts(shop)["free"] is False and drafts(shop)["left"] == 998
    assert bring(shop, 1, first=3)[0].status_code == 201


def test_the_idea_waits_for_the_plan_and_goes_on(shop: Shop) -> None:
    shop.call(switch_on, shop.db)
    bring(shop, 3)
    shop.client.put(f"{shop.path}/brief", json={**BRIEF, "category": "Soap"})
    assert idea(shop) is None  # it is being written, and was not sent off yet
    write(shop)
    refused = start(shop)
    assert refused.status_code == 409 and code(refused) == "no_plan"
    found = idea(shop)
    assert found == {"workspace_id": shop.path.rpartition("/")[2], "photos": 3}
    shop.call(give_plan, shop.db, account_of(shop))
    assert idea(shop) == found
    assert start(shop).status_code == 202
    assert idea(shop) is None  # it is on its way


def test_an_idea_of_somebody_who_leaves_does_not_wait(shop: Shop) -> None:
    write(shop)
    assert idea(shop) is not None
    [store] = shop.records("stores")
    shop.call(LeavingData(shop.db).close, store["_id"], "deletion")
    assert idea(shop) is None


def test_their_own_products_are_in_the_store(shop: Shop) -> None:
    """Nothing is found or invented. The owner names the photos, and the store has just these."""
    write(shop)
    bring(shop, 2)
    shop.start()
    assert shop.work(StandInModel())["waiting_for"] == "confirm_business"
    plan = shop.summary()
    assert plan and sum(one["count"] for one in plan["plan"]["categories"]) == 2
    shop.post("brief/summary/confirm", {"revision": plan["revision"]})
    done = shop.work(StandInModel())
    assert done["status"] == "succeeded", done
    assert shop.brand() and shop.catalog()["products"] == []
    steps = {
        one["id"]: one["state"] for one in shop.client.get(f"{shop.path}/steps").json()["steps"]
    }
    assert steps["products"] == "waiting"
    for number, one in enumerate(drafts(shop)["drafts"]):
        said = {"revision": one["revision"], "name": f"Dress {number}", "description": "",
                "category": "", "price_minor": 2500, "options": []}  # fmt: skip
        changed = shop.client.patch(f"{shop.path}/photo-drafts/{one['id']}", json=said)
        assert changed.status_code == 200, changed.text
    assert shop.post("photo-drafts/finish").status_code == 200
    assert [one["name"] for one in shop.catalog()["products"]] == ["Dress 0", "Dress 1"]
    approve(shop)
    assert build(shop, StandInModel())["status"] == "succeeded"


def test_without_photos_everything_is_as_before(shop: Shop) -> None:
    write(shop)
    shop.start()
    shop.work(StandInModel())
    plan = shop.summary()
    assert plan
    shop.post("brief/summary/confirm", {"revision": plan["revision"]})
    assert shop.work(StandInModel())["status"] == "succeeded"
    assert len(shop.catalog()["products"]) >= 6


def test_a_finished_store_waits_for_the_plan_too(shop: Shop) -> None:
    """Whoever pressed "Publish" without a plan finds back to the store after paying."""

    def ready() -> Any:
        return shop.client.get(f"{API}/account/plan").json()["ready"]

    assert ready() is None  # nothing is built yet
    version = created(shop)
    found = ready()
    assert found["workspace_id"] == shop.path.rpartition("/")[2] and found["own"] is False
    assert found["name"] == shop.client.get(shop.path).json()["name"]
    publish(shop, version)
    assert ready() is None  # shoppers can open it
