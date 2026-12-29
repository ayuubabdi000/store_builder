"""What was weak in the agents: counting, waiting, the review, and texts without a review (009)."""

import asyncio
from typing import Any

import pytest

from store_builder.jobs.services import Services
from store_builder.marketplace.base import SearchUnavailable
from store_builder.marketplace.fake import FakeSearch
from store_builder.models_gateway.stand_in import StandInModel
from tests.fakes.coding_model import BRAND, FakeModel, category
from tests.integration.test_product_search import latest
from tests.shop import Shop

CHEAP = 'Do not use "cheap". The store\'s brand avoids it.'


def write_with(word: str) -> Any:
    """A model that puts this word into its first product, whatever it is told."""

    def write(data: dict) -> dict:
        products = [
            {"id": one["id"], "name": f"Candle {letter}", "description": "It gives light."}
            for letter, one in zip("ABCDEFGH", data["listings"], strict=False)
        ]
        products[0]["description"] = f"A {word} candle."
        return {"products": products}

    return write


def usage(shop: Shop, kind: str) -> dict[str, Any]:
    [job] = shop.records("jobs", {"kind": kind})
    found: dict[str, Any] = job["usage"]
    return found


# What each agent uses


def test_each_agent_is_counted(shop: Shop) -> None:
    model = FakeModel(BRAND, write=["no JSON", write_with("nice")])
    shop.make_products(model)
    used = usage(shop, "create_store")
    agents = used["agents"]
    assert set(agents) == {"business", "brand", "product", "supervisor"}
    for name, field in (("answers", "calls"), ("input", "input_tokens"),
                        ("output", "output_tokens")):  # fmt: skip
        assert sum(one[name] for one in agents.values()) == used[field]
    assert agents["product"]["again"] == 1 and agents["brand"]["again"] == 0
    [cost] = shop.records("job_costs", {"kind": "create_store"})
    assert [one["agent"] for one in cost["agents"]] == sorted(agents)
    # Still without anybody's name, store, or text.
    assert set(cost) <= {"_id", "month", "kind", "ended", "credits", "input", "output",
                         "searches", "pictures", "cost", "agents"}  # fmt: skip


# Searching beside the brand


def test_searching_does_not_wait_for_the_brand(shop: Shop) -> None:
    asked: list[Any] = []
    searched = asyncio.Event()

    class Watched(FakeSearch):
        async def search_text(self, *arguments: Any) -> Any:
            asked.append(arguments[:2])
            searched.set()
            return await super().search_text(*arguments)

    class Slow(FakeModel):
        async def generate(self, request: Any) -> Any:
            if request.role == "brand":
                async with asyncio.timeout(10):  # the brand waits until something was searched
                    await searched.wait()
            return await super().generate(request)

    shop.search = Watched()
    model = Slow(BRAND)
    assert len(shop.make_products(model)["products"]) == 6
    assert asked and len(set(asked)) == len(asked)  # and nothing is searched twice
    assert model.sent("pick")[0]["brand"]["name"]


def test_two_categories_that_find_the_same(shop: Shop) -> None:
    """The second one still gets what the first one did not take."""
    kinds = [*category(count=3), *category(name="Gifts", count=3)]
    made = shop.make_products(FakeModel(BRAND), categories=kinds)["products"]
    assert sorted(one["category"] for one in made) == ["Candles"] * 3 + ["Gifts"] * 3


def test_searching_leaves_enough_for_the_products(shop: Shop) -> None:
    """Six groups with three searches each once used up everything, and no product was made."""
    kinds = [
        *(
            category(
                name=name, count=2, search_terms=[f"{name} {n}" for n in ("one", "two", "six")]
            )
            for name in ("Tops", "Socks", "Hats", "Bibs", "Gowns", "Mitts")
        )
    ]
    made = shop.make_products(FakeModel(BRAND), categories=[one for [one] in kinds])["products"]
    used = usage(shop, "create_store")["searches"]
    assert used <= 30 and len(made) == 12
    assert {one["category"] for one in made} == {"Tops", "Socks", "Hats", "Bibs", "Gowns", "Mitts"}


def test_a_category_without_results_is_not_searched_again(shop: Shop) -> None:
    asked: list[str] = []

    class Nothing(FakeSearch):
        async def search_text(self, marketplace: Any, words: str, most: Any) -> Any:
            asked.append(f"{marketplace}/{words}")
            return []

    shop.search = Nothing()
    shop.make_products(FakeModel(BRAND))
    assert asked and len(asked) == len(set(asked))


def test_a_search_that_failed_first_is_tried_again(shop: Shop) -> None:
    class Later(FakeSearch):
        calls = 0

        async def search_text(self, *arguments: Any) -> Any:
            type(self).calls += 1
            if self.calls <= 6:  # every try of the first search, on both marketplaces
                raise SearchUnavailable("busy")
            return await super().search_text(*arguments)

    shop.search = Later()
    assert len(shop.make_products(FakeModel(BRAND))["products"]) >= 1


# The review reads the texts


def test_the_review_sees_descriptions_and_the_tone(shop: Shop) -> None:
    model = FakeModel(BRAND)
    shop.make_products(model)
    [asked] = model.sent("review")
    assert asked["tone"] == BRAND["voice"]["tone"]
    assert all(one["description"] for one in asked["products"])


def test_an_unclear_text_is_written_again_once(shop: Shop) -> None:
    def always(data: dict) -> dict:
        return {"unsuitable": [], "unclear": [{"id": "p1", "reason": "It does not say what."}]}

    model = FakeModel(BRAND, review=[always])
    catalog = shop.make_products(model)
    # Asked for texts only the first time, so a picky model cannot go on for ever.
    assert len(model.sent("review")) == 2 and len(model.sent("pick")) == 1
    assert "It does not say what." in str(model.sent("write")[-1]["listings"][0]["problems"])
    assert all(one["notes"] == [] for one in catalog["products"])


def test_a_product_that_goes_away_needs_no_better_text(shop: Shop) -> None:
    both = [{"id": "p1", "reason": "Too plain."}]
    review = [{"unsuitable": both, "unclear": both}, {"unsuitable": []}]
    model = FakeModel(BRAND, review=review)
    shop.make_products(model)
    assert len(model.sent("pick")) == 2  # another product, and nothing else


# Words that the brand avoids, where no review follows


def add_one(shop: Shop, model: FakeModel) -> dict[str, Any]:
    assert shop.post("product-searches", {"words": "candle"}).status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded", shop.job()
    page = latest(shop)
    before = {one["id"] for one in shop.catalog()["products"]}
    chosen = next(one for one in page["results"] if not one["added"])
    body = {name: chosen[name] for name in ("marketplace", "listing_id")}
    body["category"] = "Candles"
    started = shop.post(f"product-searches/{page['id']}/add", body)
    assert started.status_code == 202, started.text
    assert shop.work(model)["status"] == "succeeded", shop.job()
    [new] = [one for one in shop.catalog()["products"] if one["id"] not in before]
    found: dict[str, Any] = new
    return found


def test_one_added_product(shop: Shop) -> None:
    shop.make_products(FakeModel(BRAND))
    good = FakeModel(BRAND, write=[write_with("cheap"), write_with("nice")])
    assert add_one(shop, good)["notes"] == []
    assert CHEAP in good.sent("write")[1]["messages"][-1]["content"]


def test_a_word_that_stays_is_named_for_the_owner(shop: Shop) -> None:
    shop.make_products(FakeModel(BRAND))
    stubborn = FakeModel(BRAND, write=[write_with("cheap")])
    assert CHEAP in add_one(shop, stubborn)["notes"]
    assert len(stubborn.sent("write")) == 2  # told once, and then the owner decides


def test_samples(shop: Shop) -> None:
    shop.search = FakeSearch()
    shop.make_products(FakeModel(BRAND, pick=[{"picks": []}]))

    def samples(data: dict) -> dict:
        texts = [
            {"name": f"Candle {n}", "description": "A cheap light.", "price": data["price_low"]}
            for n in range(data["count"])
        ]
        return {"products": texts}

    model = FakeModel(BRAND, samples=[samples])
    assert shop.post("jobs", {"kind": "create_samples"}).status_code == 202
    assert shop.work(model)["status"] == "succeeded"
    made = shop.catalog()["products"]
    assert made and all(CHEAP in one["notes"] for one in made)
    assert len(model.sent("samples")) == 2


# More than one request at a time


@pytest.mark.parametrize("most", [1, 3])
async def test_as_many_at_once_as_the_setting_says(most: int) -> None:
    services = Services(StandInModel(), None, FakeSearch(),  # type: ignore[arg-type]
                        model_turn=asyncio.Semaphore(most))  # fmt: skip
    now = highest = 0

    async def one() -> None:
        nonlocal now, highest
        async with services.model_turn:
            now += 1
            highest = max(highest, now)
            await asyncio.sleep(0.01)
            now -= 1

    await asyncio.gather(*(one() for _ in range(9)))
    assert highest == most
