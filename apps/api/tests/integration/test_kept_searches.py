"""Good suppliers first, on the page and for the AI, and no search is paid for twice (011)."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.marketplace.base import Candidate
from store_builder.marketplace.fake import FakeSearch
from store_builder.models_gateway.stand_in import StandInModel
from store_builder.sourcing.ranking import points
from tests.fakes.coding_model import BRAND, FakeModel, category
from tests.integration.test_product_search import latest
from tests.shop import Shop

PLAN = {"categories": category(count=6, search_terms=["nothing"])}


class Counted(FakeSearch):
    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    async def search_text(self, marketplace: Any, words: str, *rest: Any, **only: Any) -> Any:
        self.asked.append((marketplace, words))
        return await super().search_text(marketplace, words, *rest, **only)


@pytest.fixture
def counted(shop: Shop) -> Counted:
    shop.make_products(**PLAN)
    shop.search = Counted()
    return shop.search


def search(shop: Shop, words: str = "candle", **more: Any) -> Any:
    answer = shop.post("product-searches", {"words": words, **more})
    assert answer.status_code == 202, answer.text
    assert shop.work(StandInModel())["status"] == "succeeded"
    return latest(shop)


def test_the_page_shows_the_best_first(shop: Shop, counted: Counted) -> None:
    found = search(shop)["results"]
    kept = {one["listing_id"]: one["details"]["candidate"] for one in
            shop.records("product_candidates")}  # fmt: skip
    order = [points(Candidate.model_validate(kept[one["listing_id"]])) for one in found]
    assert len(order) > 4 and order == sorted(order, reverse=True) and len(set(order)) > 2
    of_1688 = next(one for one in found if one["marketplace"] == "1688")["facts"]
    assert of_1688["verified"] is None and of_1688["years"] is not None


def test_only_verified_and_only_ready(shop: Shop, counted: Counted) -> None:
    everything = search(shop)["results"]
    for name, fact in (("only_verified", "verified"), ("only_ready", "ready_to_ship")):
        found = search(shop, **{name: True})
        want = {one["listing_id"] for one in everything if one["facts"][fact]}
        assert want and {one["listing_id"] for one in found["results"]} == want
        assert found["not_searched"] == ["1688"]
    # 1688 is not even asked, because each question costs money.
    assert [place for place, _ in counted.asked].count("1688") == 1
    wrong = {"words": "candle", "marketplaces": ["1688"], "only_verified": True}
    assert shop.post("product-searches", wrong).status_code == 422


def test_the_same_search_is_paid_for_once(
    shop: Shop, counted: Counted, app: FastAPI, checkpoints: Any
) -> None:
    [before] = shop.records("search_use")
    first = search(shop, "Beeswax  Candle")
    assert len(counted.asked) == 2
    visitor = TestClient(app, headers=dict(shop.client.headers))
    visitor.portal = shop.client.portal
    other = Shop(app, visitor, checkpoints, "other@example.com")
    other.make_products(**PLAN)
    asked = len(counted.asked)
    other.search = counted
    again = search(other, "beeswax candle")
    assert len(counted.asked) == asked
    assert [r["listing_id"] for r in again["results"]] == [r["listing_id"] for r in
                                                           first["results"]]  # fmt: skip
    # Other limits are another search.
    search(other, "beeswax candle", max_quantity=15)
    assert len(counted.asked) == asked + 2
    [after] = shop.records("search_use")
    assert after["_id"] == f"{datetime.now(UTC):%Y-%m}" and after["searches"] > before["searches"]


def test_kept_answers_name_nobody(shop: Shop, counted: Counted) -> None:
    search(shop, "a very private wish")
    kept = [one for one in shop.records("search_answers") if one["found"]]
    assert kept and all(set(one) == {"_id", "found", "delete_at"} for one in kept)
    [store] = shop.records("stores")
    text = str(kept)
    for private in ("private wish", str(store["_id"]), str(store["workspace_id"])):
        assert private not in text.replace("A very private wish,", "")
    assert all(one["delete_at"] <= datetime.now(UTC) + timedelta(hours=24) for one in kept)


def test_it_ends_after_a_day(shop: Shop, counted: Counted) -> None:
    search(shop)

    async def older() -> None:
        over = {"$set": {"delete_at": datetime.now(UTC) - timedelta(seconds=1)}}
        await shop.db["search_answers"].update_many({}, over)

    shop.call(older)
    search(shop)
    assert len(counted.asked) == 4


def test_a_failure_is_not_kept(shop: Shop, counted: Counted) -> None:
    shop.post("product-searches", {"words": "offline"})
    assert shop.work(StandInModel())["status"] == "failed"
    tried = len(counted.asked)
    shop.post("product-searches", {"words": "offline"})
    shop.work(StandInModel())
    assert len(counted.asked) == 2 * tried


def test_the_owner_reads_why_and_the_ai_learns_nothing(shop: Shop) -> None:
    model = FakeModel(BRAND)
    products = shop.make_products(model)["products"]
    chosen = [one["private"] for one in products if one["private"]]
    assert chosen and all(one["reason"].startswith("It fits the search") for one in chosen)
    assert any(one["facts"]["years"] is not None for one in chosen)
    asked = [{k: v for k, v in one.items() if k != "messages"} for one in model.product_requests]
    assert {"pick", "write"} <= {one["task"] for one in asked}
    sent = json.dumps(asked)
    for word in ("verified", "supplier", "response", "ready_to_ship", "Delivery by", "years"):
        assert word not in sent, word


def test_what_the_owner_chose_needs_no_reason(shop: Shop, counted: Counted) -> None:
    found = search(shop, "cotton t-shirt")
    one = found["results"][0]
    choice = {"marketplace": one["marketplace"], "listing_id": one["listing_id"],
              "category": "Candles"}  # fmt: skip
    assert shop.post(f"product-searches/{found['id']}/add", choice).status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded"
    [product] = shop.catalog()["products"]
    assert product["private"]["reason"] is None
    assert product["private"]["facts"] == one["facts"]
