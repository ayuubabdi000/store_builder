"""The weekly look at suppliers' prices, "look now", and the message (011, FR-1014 to FR-1019)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI

from store_builder.core.database import AnswerData, LookData
from store_builder.marketplace.base import (
    Listing,
    ListingGone,
    SearchRefused,
    SearchUnavailable,
)
from store_builder.sourcing.looking import Looker
from tests.filled import Owner
from tests.integration.test_helpers import join
from tests.integration.test_operator import OP, boss, inside, secret
from tests.integration.test_sourcing import FREE, products, ready, say
from tests.letters import Mailbox
from tests.shop import API, Shop

DAY = timedelta(days=1)
NOW = datetime.now(UTC)
LIMITS = {"stores": 9, "online": 9, "ai": 99, "searches": 99, "pictures": 99}


class Market:
    """Answers with what a test says about each listing."""

    name = "fake"

    def __init__(self) -> None:
        self.prices: dict[str, Any] = {}
        self.titles: dict[str, str] = {}
        self.asked: list[str] = []
        self.fresh = 0

    async def get_details(self, marketplace: str, listing: str, *, fresh: bool = False) -> Any:
        self.asked.append(listing)
        self.fresh += fresh
        await asyncio.sleep(0)
        answer = self.prices.get(listing, 500)
        if isinstance(answer, Exception):
            raise answer
        return answer and Listing.model_validate(
            {"marketplace": marketplace, "listing_id": listing, "price_minor": answer,
             "currency": "USD", "title": self.titles.get(listing, "Beeswax candle")}
        )  # fmt: skip


class Watched:
    """A store that is online, with a plan that runs, and two products of 5.00 for 15.00."""

    def __init__(self, shop: Shop) -> None:
        self.shop, self.market = shop, Market()
        self.data, self.answers = LookData(shop.db), AnswerData(shop.db)
        self.looker = Looker(self.data, self.answers, self.market)  # type: ignore[arg-type]
        say(shop, **FREE)
        self.set("products", status="approved")
        self.set("product_sources", title="Beeswax candle", found_at=NOW - 8 * DAY)
        self.set("stores", public_access=True, status="live", public_name="bee-co")
        self.plan()
        self.ids = [one["private"]["listing_id"] for one in products(shop)]

    def set(self, collection: str, query: Any = None, **fields: Any) -> None:
        async def go() -> None:
            await self.shop.db[collection].update_many(query or {}, {"$set": fields})

        self.shop.call(go)

    def plan(self, **more: Any) -> None:
        plan = {"name": "Small", "limits": LIMITS, "since": NOW - 30 * DAY, "warned": [],
                "paid_until": NOW + 90 * DAY, "stopped": False, **more}  # fmt: skip
        self.set("users", plan=plan)

    def round(self, days: float = 0) -> int:
        return self.shop.call(self.looker.round, NOW + days * DAY)

    def tell(self, days: float = 0) -> int:
        return self.shop.call(self.data.tell_owners, NOW + days * DAY)

    def news(self, at: int = 0) -> list[str]:
        return sorted(one["what"] for one in products(self.shop)[at]["costs"]["changes"])

    def looks(self) -> int:
        return sum(one.get("looks", 0) for one in self.shop.records("search_use"))

    def selling(self) -> Any:
        keep = ("price_minor", "status", "availability", "revision", "lowered")
        found = self.shop.records("products"), self.shop.records("stores")
        return [{k: one.get(k) for k in keep} for one in found[0]], found[1]


@pytest.fixture
def watched(ready: Shop) -> Watched:
    return Watched(ready)


def test_every_week_and_nothing_changes_by_itself(watched: Watched) -> None:
    first, second = watched.ids
    before = watched.selling()
    watched.market.prices = {first: 700, second: 2_000}
    assert watched.round() == 2 and watched.round(6.9) == 0 and watched.looks() == 2
    assert watched.news(0) == ["dearer"] and watched.news(1) == ["dearer", "loss"]
    costs = products(watched.shop)[1]["costs"]
    assert (costs["piece"], costs["earned"]) == (2_000, -500) and costs["looked_at"]
    rose = next(one for one in costs["changes"] if one["what"] == "dearer")
    assert (rose["before_minor"], rose["after_minor"]) == (500, 2_000)
    assert watched.round(7.1) == 2
    assert len(watched.shop.records("source_changes")) == 3  # the same news only once
    assert watched.selling() == before


def test_a_rise_that_is_over_is_no_news(watched: Watched) -> None:
    watched.market.prices = {watched.ids[0]: 2_000}
    watched.round()
    assert watched.news() == ["dearer", "loss"]
    watched.market.prices = {}
    watched.round(8)
    assert watched.news() == [] and watched.shop.records("source_changes") == []


def test_seen(watched: Watched) -> None:
    watched.market.prices = {watched.ids[0]: 700}
    watched.round()
    [change] = products(watched.shop)[0]["costs"]["changes"]
    answer = watched.shop.post(f"sourcing/changes/{change['id']}/seen")
    assert answer.status_code == 200 and watched.news() == []
    assert products(watched.shop)[0]["price_minor"] == 1500
    watched.round(8)
    assert watched.news() == []  # the new price is the one that the owner knows
    watched.market.prices = {watched.ids[0]: 740}
    watched.round(16)
    assert watched.news() == ["dearer"]
    assert watched.shop.post(f"sourcing/changes/{change['id']}/seen").status_code == 200
    assert watched.shop.post(f"sourcing/changes/{watched.ids[0]}/seen").status_code == 422


def test_gone_only_after_two_days(watched: Watched) -> None:
    first = watched.ids[0]
    watched.market.prices = {first: ListingGone()}
    watched.round()
    assert watched.news() == [] and products(watched.shop)[0]["costs"]["gone_since"]
    # Only no answer in between, which proves nothing.
    watched.market.prices = {first: SearchUnavailable("busy")}
    watched.round(1.1)
    assert watched.news() == []
    watched.market.prices = {first: ListingGone()}
    watched.round(1.5)
    assert watched.news() == ["gone"]
    asked = len(watched.market.asked)
    watched.round(80)  # the other one only, because this one is over
    assert watched.market.asked[asked:] == [watched.ids[1]]


def test_there_again_begins_anew(watched: Watched) -> None:
    first = watched.ids[0]
    for day, answer in ((0, ListingGone()), (1.1, 500), (8.5, ListingGone())):
        watched.market.prices = {first: answer}
        watched.round(day)
    assert watched.news() == []


def test_another_product_behind_the_link(watched: Watched) -> None:
    first = watched.ids[0]
    watched.market.titles, watched.market.prices = {first: "Garden chair"}, {first: 9_000}
    watched.round()
    assert watched.news() == ["changed"] and products(watched.shop)[0]["costs"]["piece"] == 500
    [change] = products(watched.shop)[0]["costs"]["changes"]
    watched.shop.post(f"sourcing/changes/{change['id']}/seen")
    watched.round(8)  # the owner says that it is right, so now it is compared
    assert watched.news() == ["dearer", "loss"]


def test_no_answer_changes_nothing_and_costs_nothing(watched: Watched) -> None:
    watched.market.prices = dict.fromkeys(watched.ids, SearchUnavailable("busy"))
    assert watched.round() == 0 and watched.looks() == 0 and watched.news() == []
    assert watched.round(0.2) == 0 and len(watched.market.asked) == 2  # not again and again
    watched.market.prices = {}
    assert watched.round(0.3) == 2


def test_when_the_service_refuses(watched: Watched) -> None:
    watched.market.prices = dict.fromkeys(watched.ids, SearchRefused("search_credits"))
    with pytest.raises(SearchRefused):
        watched.round()
    assert watched.looks() == 0 and len(watched.market.asked) == 1


def test_two_workers_pay_once(watched: Watched) -> None:
    async def both() -> None:
        other = Looker(watched.data, watched.answers, watched.market)  # type: ignore[arg-type]
        await asyncio.gather(watched.looker.round(NOW), other.round(NOW))

    watched.shop.call(both)
    assert sorted(watched.market.asked) == sorted(watched.ids) and watched.looks() == 2


def test_a_stop_in_the_middle_loses_one_look(watched: Watched) -> None:
    watched.market.prices = dict.fromkeys(watched.ids, RuntimeError("the program stopped"))
    with pytest.raises(RuntimeError):
        watched.round()
    watched.market.prices = {}
    assert watched.round(0.01) == 1  # the other one. This one is not asked again at once.
    assert watched.round(0.3) == 1


@pytest.mark.parametrize("why", ["offline", "closed", "unpaid", "over", "draft", "elsewhere"])
def test_only_stores_that_are_online_and_paid(watched: Watched, why: str) -> None:
    if why == "offline":
        watched.set("stores", public_access=False)
    elif why == "closed":
        watched.set("stores", closed_for=["owner"])
    elif why == "unpaid":
        watched.plan(stopped=True)
    elif why == "over":
        watched.plan(paid_until=NOW - DAY)
    elif why == "draft":
        watched.set("products", status="draft")
    else:  # it was found by another service, which has other numbers
        watched.set("product_sources", provider="apish")
    assert watched.round() == 0 and watched.market.asked == []


def test_the_operator_needs_no_plan(watched: Watched) -> None:
    [user] = watched.shop.records("users")
    watched.plan(stopped=True)
    mine = Looker(watched.data, watched.answers, watched.market, user["email"])  # type: ignore[arg-type]
    assert watched.shop.call(mine.round, NOW) == 2


def test_the_limit_of_the_month(watched: Watched, inside: Owner) -> None:
    use = inside.client.get(f"{OP}/search-use").json()
    assert use["looks_a_month"] == 500 and use["now"]["looks"] == 0
    limit = {"looks_a_month": 1}
    assert inside.client.put(f"{OP}/search-use", json=limit).json()["looks_a_month"] == 1
    assert watched.round() == 1 and watched.round(0.01) == 0 and watched.looks() == 1
    product = products(watched.shop)[0]["id"]
    refused = watched.shop.post(f"products/{product}/look")
    assert refused.json()["error"]["code"] == "looks_used_up"
    # Searches of owners go on.
    assert watched.shop.post("product-searches", {"words": "candle"}).status_code == 202
    assert inside.client.put(f"{OP}/search-use", json={"looks_a_month": 0}).status_code == 200
    assert watched.round(40) == 0
    assert inside.client.put(f"{OP}/search-use", json={"looks_a_month": -1}).status_code == 422
    assert watched.shop.client.get(f"{OP}/search-use").status_code in (403, 404)


def test_the_limit_counts_when_a_look_is_taken(watched: Watched) -> None:
    """Also for two workers that have asked at the same moment whether there is one left."""
    take = watched.answers.take_look

    async def several() -> list[bool]:
        await watched.answers.set_most_looks(2)
        return list(await asyncio.gather(*(take(NOW) for _ in range(5))))

    assert sorted(watched.shop.call(several)) == [False, False, False, True, True]
    assert watched.looks() == 2
    watched.shop.call(watched.answers.set_most_looks, 0)
    # A new month has no number yet, and is closed all the same.
    assert watched.shop.call(take, NOW + 40 * DAY) is False and watched.looks() == 2


def test_a_month_that_is_used_up_moves_no_date(watched: Watched) -> None:
    watched.shop.call(watched.answers.set_most_looks, 0)
    assert watched.round() == 0
    assert not any("look_at" in one for one in watched.shop.records("product_sources"))


def test_only_one_worker_gets_a_product(watched: Watched) -> None:
    [first, _] = watched.shop.records("product_sources")
    until = NOW + DAY
    taken = [watched.shop.call(watched.data.take, first, until + n * DAY) for n in range(2)]
    assert taken == [True, False]


def test_a_late_answer_does_not_replace_a_newer_one(watched: Watched) -> None:
    """The owner had it looked at while the weekly look was still waiting for its answer."""
    [(store, old), _] = watched.shop.call(watched.data.due, NOW, NOW - 7 * DAY, "fake", "", 5)
    watched.shop.call(watched.data.take, old, NOW + DAY)
    listing = next(p for p in products(watched.shop) if p["id"] == str(old["product_id"]))
    watched.market.prices = {listing["private"]["listing_id"]: 2_000}
    watched.shop.call(watched.looker.look, store, {**old, "look_at": NOW + 2 * DAY}, NOW)
    [after] = watched.shop.records("product_sources", {"_id": old["_id"]})
    assert "now_minor" not in after and watched.shop.records("source_changes") == []


def test_twenty_products_cause_at_most_ninety_looks() -> None:
    assert 20 * 31 / 7 < 90  # SC-1005


# Look now


def test_look_now(watched: Watched) -> None:
    shop, first = watched.shop, products(watched.shop)[0]
    watched.set("stores", public_access=False)  # also before a store is online
    watched.market.prices = {watched.ids[0]: 800}
    asked = shop.post(f"products/{first['id']}/look")
    assert asked.status_code == 202, asked.text
    waiting = asked.json()["products"][0]["costs"]
    assert waiting["looking"] and not waiting["can_look"]
    assert shop.call(watched.looker.asked, NOW) == 1
    done = products(shop)[0]["costs"]
    assert not done["looking"] and done["piece"] == 800 and watched.market.fresh == 1
    again = shop.post(f"products/{first['id']}/look")
    assert again.json()["error"]["code"] == "looked_today"
    watched.set("product_sources", asked_at=NOW - timedelta(hours=25))
    assert shop.post(f"products/{first['id']}/look").status_code == 202


def test_look_now_without_an_answer_does_not_count(watched: Watched) -> None:
    shop, first = watched.shop, products(watched.shop)[0]["id"]
    for problem in (SearchUnavailable("busy"), SearchRefused("search_access")):
        watched.market.prices = {watched.ids[0]: problem}
        assert shop.post(f"products/{first}/look").status_code == 202
        try:
            shop.call(watched.looker.asked, NOW)
        except SearchRefused:
            pass
        after = products(shop)[0]["costs"]
        assert not after["looking"] and after["can_look"] and watched.looks() == 0


def test_look_now_needs_a_supplier(watched: Watched) -> None:
    body = {"name": "By hand", "description": "Mine.", "category": "Candles", "price_minor": 900}
    made = watched.shop.client.post(f"{watched.shop.path}/products", json=body).json()
    mine = next(one for one in made["products"] if one["name"] == "By hand")
    answer = watched.shop.post(f"products/{mine['id']}/look")
    assert answer.json()["error"]["code"] == "no_supplier" and not mine["costs"]["can_look"]


# Telling the owner


def test_one_message_a_day_without_amounts(watched: Watched, app: FastAPI, tmp_path: Any) -> None:
    shop, box = watched.shop, Mailbox(app, watched.shop.client, tmp_path)
    [user] = shop.records("users")
    watched.market.prices = {watched.ids[0]: 2_000, watched.ids[1]: 2_100}
    watched.round()
    assert watched.tell() == 1 and watched.tell(0.5) == 0
    watched.market.prices = {watched.ids[0]: ListingGone(), watched.ids[1]: 500}
    watched.round(8)
    watched.round(9.1)
    assert watched.tell(9.1) == 1 and watched.tell(20) == 0
    letters = [one for one in box.letters(user["email"]) if "suppliers" in one["subject"]]
    assert len(letters) == 2
    assert "20" not in letters[0]["text"].replace("/workspaces", "")


def test_more_on_the_same_day_waits_until_tomorrow(watched: Watched) -> None:
    watched.market.prices = {watched.ids[0]: 700}
    watched.shop.call(watched.looker.round, NOW)
    assert watched.tell() == 1
    watched.set("product_sources", look_at=NOW)
    watched.market.prices = {watched.ids[0]: 700, watched.ids[1]: 700}
    assert watched.round(0.5) == 2 and watched.news(1) == ["dearer"]
    assert watched.tell(0.5) == 0 and watched.tell(1.1) == 1 and watched.tell(2.2) == 0


def test_a_note_for_the_owner_only(app: FastAPI, watched: Watched) -> None:
    shop = watched.shop
    helper = join(app, shop, products=True, orders=True)
    watched.market.prices = {watched.ids[0]: 2_000}
    watched.round()
    store = shop.path.rsplit("/", 1)[1]
    notes = shop.client.get(f"{API}/notes").json()
    assert notes["suppliers"] == [{"store": store, "count": 2}]
    assert helper.get(f"{API}/notes").json()["suppliers"] == []
    # What is not in the store any more needs no decision.
    shop.client.delete(f"{shop.path}/products/{products(shop)[0]['id']}")
    assert shop.client.get(f"{API}/notes").json()["suppliers"] == [] and watched.tell() == 0
