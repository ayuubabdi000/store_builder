"""Both search adapters follow one contract. The API.SH answers are the ones it documents."""

from collections.abc import Callable
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from store_builder.core.config import Settings
from store_builder.marketplace.apish import ApishSearch
from store_builder.marketplace.base import (
    MARKETPLACES,
    Facts,
    ListingGone,
    MarketplaceSearch,
    SearchPhoto,
    SearchRefused,
    SearchUnavailable,
    grams,
)
from store_builder.marketplace.fake import FakeSearch

PHOTO = "https://s.alicdn.com/@sc04/kf/H1.jpg_300x300.jpg"
ALIBABA = {
    "id": "1601850638286",
    "title": "Magnetic Case\u0000  for phones",
    "url": "https://www.alibaba.com/product-detail/x_1601850638286.html",
    "image": PHOTO,
    "price_min": 1.75,
    "price_max": 2,
    "currency": "USD",
    "quantity_prices": [
        {"min_quantity": 1000, "max_quantity": 4999, "price": 1.8, "unit": "pieces"},
        {"min_quantity": 20, "max_quantity": 999, "price": 2, "unit": "pieces"},
    ],
    "min_order": "20 pieces",
    "supplier": {"name": "Foshan Ltd."},
}
OFFER = {
    "offer_id": "893290359232",
    "url": "https://detail.1688.com/offer/893290359232.html",
    "title": "手机壳",
    "image": "https://cbu01.alicdn.com/img/ibank/x.jpg",
    "price": 1.65,
    "currency": "CNY",
    "shop": {"name": "深圳市"},
}
ANSWERS: dict[str, Any] = {
    "/alibaba/v1/search": {"products": [ALIBABA, {"id": None}, "broken"]},
    "/alibaba/v1/image-search": {"products": [{**ALIBABA, "quantity_prices": []}]},
    "/1688/v1/search": {"items": [OFFER]},
    "/alibaba/v1/product": {
        "id": "1601850638286",
        "title": "Case",
        "price": {"currency": "USD", "tiers": [{"min_quantity": 2, "price": 2.99}]},
        "min_order": {"quantity": 2, "unit": "pieces"},
        "images": ["http://evil.example/x.jpg", PHOTO],
        "options": [{"name": "color", "values": [{"name": "Black"}, {"name": "Red"}]}],
        "skus": [{"id": 1, "price": 3, "options": ["Red"]}],
        "attributes": [{"name": "battery", "value": "Yes"}, {"name": "", "value": "x"}],
        "supplier": {"name": "Shenzhen Ltd."},
    },
    "/1688/v1/product": {
        "offer_id": "893290359232",
        "title": "手机壳",
        "currency": "CNY",
        "price_range": [{"price": 4.5, "min_quantity": 2}, {"price": 5.99, "min_quantity": 2}],
        "min_order_quantity": 2,
        "images": [OFFER["image"]],
        "sku_props": [{"name": "颜色", "values": [{"name": "黑色", "image": None}]}],
        "skus": [{"attributes": ["黑色"], "price": 4.5}],
        "attributes": [],
        "shop": {"company": "广州"},
    },
}


def apish(answer: Callable[[httpx.Request], httpx.Response] | None = None) -> ApishSearch:
    def documented(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ANSWERS[request.url.path])

    return ApishSearch("test-key", transport=httpx.MockTransport(answer or documented))


@pytest.mark.parametrize("search", [apish(), FakeSearch()], ids=["apish", "fake"])
async def test_contract(search: MarketplaceSearch) -> None:
    for place in MARKETPLACES:
        found = await search.search_text(place, "phone case", 20)
        assert found and all(c.marketplace == place for c in found)
        assert all(c.price_minor and c.currency in ("USD", "CNY") for c in found)
        listing = await search.get_details(place, found[0].listing_id)
        assert listing and listing.listing_id == found[0].listing_id and listing.price_minor
    assert await search.search_image("alibaba", SearchPhoto(b"x", "https://a.test/x"), None)
    assert await search.search_image("1688", SearchPhoto(b"x"), None) is None


async def test_apish_reads_the_documented_answers() -> None:
    [case] = await apish().search_text("alibaba", "case", 20)
    assert (case.title, case.price_minor, case.min_quantity) == (
        "Magnetic Case for phones",
        200,  # the price of the smallest order, not the lowest price
        20,
    )
    assert (case.supplier_name, case.photo_url) == ("Foshan Ltd.", PHOTO)
    [offer] = await apish().search_text("1688", "case", 20)
    assert (offer.price_minor, offer.currency, offer.min_quantity) == (165, "CNY", None)

    details = await apish().get_details("alibaba", "1601850638286")
    assert details and (details.price_minor, details.min_quantity) == (299, 2)
    assert details.photo_url is None  # the first photo is not on an approved host
    assert [(v.choices, v.price_minor) for v in details.variants] == [(["Red"], 300)]
    assert [a.name for a in details.attributes] == ["battery"]
    other = await apish().get_details("1688", "893290359232")
    assert other and (other.price_minor, other.options[0].values) == (599, ["黑色"])


async def test_facts_that_1688_lists_elsewhere() -> None:
    """Live answers can have an empty "attributes", with the facts in "raw" (T114)."""
    facts = [{"name": "主面料成分", "value": "棉"}, {"name": "x"}, None]
    answer = {
        **ANSWERS["/1688/v1/product"],
        "raw": {"data": {"productAttributes": {"fields": {"data": facts}}}},
    }
    found = await apish(lambda _: httpx.Response(200, json=answer)).get_details("1688", "1")
    assert found and [(a.name, a.value) for a in found.attributes] == [("主面料成分", "棉")]
    for raw in (None, [], {"data": []}, {"data": {"productAttributes": {"fields": 1}}}):
        broken = {**answer, "raw": raw}
        search = apish(lambda _, body=broken: httpx.Response(200, json=body))
        listing = await search.get_details("1688", "1")
        assert listing and listing.attributes == []


async def test_apish_requests() -> None:
    sent: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={})

    search = apish(answer)
    await search.search_text("alibaba", "mug & cup", 20)
    await search.search_text("1688", "mug", 20)
    await search.search_image("alibaba", SearchPhoto(b"x", "https://a.test/secret"), None)
    assert all(r.headers["x-api-key"] == "test-key" and r.method == "GET" for r in sent)
    assert all("test-key" not in str(r.url) for r in sent)
    assert [dict(r.url.params) for r in sent] == [
        {"q": "mug & cup", "max_moq": "20"},
        {"q": "mug"},
        {"url": "https://a.test/secret"},
    ]


@pytest.mark.parametrize(
    ("status", "problem"),
    [
        (401, "search_access"),
        (402, "search_credits"),
        (502, SearchUnavailable),
        (302, SearchUnavailable),
    ],
)
async def test_apish_problems(status: int, problem: Any) -> None:
    search = apish(lambda _: httpx.Response(status, json={}))
    if isinstance(problem, str):
        with pytest.raises(SearchRefused) as refused:
            await search.search_text("1688", "mug", None)
        assert refused.value.code == problem
    else:
        with pytest.raises(problem):
            await search.search_text("1688", "mug", None)


async def test_apish_finds_nothing_or_answers_nonsense() -> None:
    missing = apish(lambda _: httpx.Response(404, json={"error": "x"}))
    assert await missing.search_text("alibaba", "x", None) == []
    for body in (b"<html>", b"[]"):
        broken = apish(lambda _, body=body: httpx.Response(200, content=body))
        with pytest.raises(SearchUnavailable):
            await broken.search_text("alibaba", "x", None)

    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    with pytest.raises(SearchUnavailable):
        await apish(slow).search_text("alibaba", "x", None)


def test_settings() -> None:
    for wrong in ({"token": ""}, {"token": "x", "url": "http://plain.example"}):
        with pytest.raises(ValueError):
            ApishSearch(**wrong)
    base = {"mongodb_uri": "mongodb://x", "_env_file": None}
    real = {
        "app_env": "production",
        "coding_model_provider": "compatible",
        "image_model_provider": "off",
        "deployment_provider": "off",
        "sandbox_runtime": "runsc",
        "preview_origin": "https://previews.test",
        "preview_signing_secret": "x" * 32,
    }
    with pytest.raises(ValidationError):
        Settings(**base, **real)
    settings = Settings(**base, **real, marketplace_provider="apish")
    assert not settings.photo_search
    assert Settings(**base).photo_search
    plain = {**real, "marketplace_provider": "apish", "sandbox_runtime": ""}
    with pytest.raises(ValidationError, match="SANDBOX_RUNTIME"):
        Settings(**base, **plain)


async def test_the_fake_shows_every_kind_of_result() -> None:
    fake = FakeSearch()
    assert await fake.search_text("alibaba", "nothing", None) == []
    with pytest.raises(SearchUnavailable):
        await fake.search_text("alibaba", "offline", None)
    made_up = await fake.search_text("1688", "garden gnome", None)
    assert len(made_up) == 3
    assert await FakeSearch().get_details("1688", made_up[0].listing_id)  # after a restart


FULL = {
    **ALIBABA,
    "ready_to_ship": True,
    "delivery_estimate": "Delivery by Jan 08",
    "supplier": {
        "name": "Foshan Ltd.", "verified": True, "years": 9, "response_rate": "99.3%",
        "response_time": "≤1h",
    },
    "reviews": {"score": 4.8, "count": 312, "product_score": 5},
}  # fmt: skip


def answering(body: Any, status: int = 200) -> ApishSearch:
    return apish(lambda _: httpx.Response(status, json=body))


async def test_facts_about_a_supplier() -> None:
    """As their description of 2026-12-29 writes them."""
    [found] = await answering({"products": [FULL]}).search_text("alibaba", "case", None)
    assert found.facts == Facts(
        verified=True, ready_to_ship=True, years=9, score=480, count=312, response=99,
        delivery="Delivery by Jan 08",
    )  # fmt: skip
    offer = {**OFFER, "years_on_platform": 7, "powerful_merchant": True, "tags": ["48小时发货"]}
    [other] = await answering({"items": [offer]}).search_text("1688", "case", None)
    assert other.facts == Facts(years=7)  # a "powerful merchant" is not a verified one

    supplier = {"name": "S", "verified": False, "years": 3, "on_time_delivery": "99.1%",
                "rating": 4.9, "rated_orders": 40}  # fmt: skip
    details = {**ANSWERS["/alibaba/v1/product"], "supplier": supplier}
    listing = await answering(details).get_details("alibaba", "1")
    assert listing and listing.facts == Facts(
        verified=False, years=3, on_time=99, score=490, count=40
    )
    rated = {**ANSWERS["/1688/v1/product"], "rating": {"score": 4.5, "reviews": 88}}
    listing = await answering(rated).get_details("1688", "1")
    assert listing and listing.facts == Facts(score=450, count=88)


@pytest.mark.parametrize(
    "strange",
    [
        {"supplier": None, "reviews": None, "ready_to_ship": None, "delivery_estimate": None},
        {"supplier": "x", "reviews": [], "ready_to_ship": "yes", "delivery_estimate": 5},
        {"supplier": {"verified": 1, "years": -1, "response_rate": "fast"}, "reviews": {}},
        {"supplier": {"years": True, "response_rate": "140%"}, "reviews": {"score": 5}},
        {"supplier": {"years": 999}, "reviews": {"score": 9, "count": 5}},
        {"supplier": {}, "reviews": {"score": 5, "count": 0}, "delivery_estimate": "  "},
    ],
)
async def test_a_strange_fact_is_not_known(strange: Any) -> None:
    """And it never costs us the product."""
    body = {"products": [{**FULL, "ready_to_ship": None, "delivery_estimate": None, **strange}]}
    [found] = await answering(body).search_text("alibaba", "case", None)
    assert found.facts == Facts()


async def test_only_what_somebody_vouches_for() -> None:
    sent: list[httpx.Request] = []

    def keep(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"products": [FULL]})

    search = apish(keep)
    await search.search_text("alibaba", "mug", None, verified=True, ready=True)
    await search.search_image("alibaba", SearchPhoto(b"x", "https://a.test/x"), None, ready=True)
    assert await search.search_text("1688", "mug", None, verified=True) == []
    assert [dict(one.url.params) for one in sent] == [
        {"q": "mug", "verified_supplier": "true", "ready_to_ship": "true"},
        {"url": "https://a.test/x", "ready_to_ship": "true"},
    ]


async def test_a_removed_product_is_not_the_same_as_a_wrong_question() -> None:
    for place in MARKETPLACES:
        with pytest.raises(ListingGone):
            await answering({"error": "gone"}, 404).get_details(place, "1")
        assert await answering({"error": "bad id"}, 400).get_details(place, "1") is None
        assert await answering({"error": "nothing"}, 404).search_text(place, "x", None) == []


def test_a_weight_is_read_and_never_guessed() -> None:
    assert [grams(one) for one in (0.35, 2, 0.0001)] == [350, 2000, 1]
    for unknown in (None, 0, -1, "0.35", True, 1001, float("nan")):
        assert grams(unknown) is None


async def test_the_smallest_order_in_a_search_of_1688() -> None:
    """Seen in real answers on 2026-12-30. So nobody pays for the details of what is too much."""
    offers = [
        {**OFFER, "offer_id": str(number), "min_order": least}
        for number, least in enumerate((1, 200, None), start=1)
    ]
    found = await answering({"items": offers}).search_text("1688", "case", None)
    assert [one.min_quantity for one in found] == [1, 200, None]
    few = await answering({"items": offers}).search_text("1688", "case", 100)
    assert [one.listing_id for one in few] == ["1", "3"]  # what is not known stays


async def test_a_supplier_without_reviews_is_unknown_and_not_bad() -> None:
    """As real answers write it: zero stars from nobody, and nothing at all."""
    reviews = {"reviews": {"score": 0, "count": 0}, "delivery_estimate": None}
    [found] = await answering({"products": [{**FULL, **reviews}]}).search_text(
        "alibaba", "case", None
    )
    assert found.facts.score is None and found.facts.count is None
    details = {
        **ANSWERS["/alibaba/v1/product"],
        "supplier": {"name": "S", "rating": None, "rated_orders": None},
        "packaging": {"size_cm": None, "weight_kg": None, "volume": None},
    }
    listing = await answering(details).get_details("alibaba", "1")
    assert listing and listing.facts == Facts() and listing.weight_grams is None
