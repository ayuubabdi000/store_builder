"""Searching with words and photos, and choosing results (FR-044, FR-045, FR-047)."""

import io
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from store_builder.marketplace.fake import FakeSearch
from store_builder.marketplace.photos import MOST_BYTES, hash_token
from store_builder.models_gateway.stand_in import StandInModel
from tests.conftest import ORIGIN
from tests.fakes.coding_model import FakeModel, category
from tests.shop import Shop

PLAN = {"categories": category(count=6, search_terms=["nothing"])}
SECRET = "taken at home"


def photo(kind: str = "JPEG", size: tuple[int, int] = (400, 300)) -> bytes:
    image = Image.new("RGB", size, "teal")
    exif = image.getexif()
    exif[0x010E] = SECRET
    out = io.BytesIO()
    image.save(out, kind, exif=exif)
    return out.getvalue()


def latest(shop: Shop) -> Any:
    return shop.client.get(f"{shop.path}/product-searches").json()["latest"]


def send_photo(shop: Shop, data: bytes, **query: Any) -> Any:
    address = f"{shop.path}/product-searches/photo"
    return shop.client.post(address, content=data, params=query)


def test_searching_with_words_and_adding_a_result(shop: Shop) -> None:
    assert shop.make_products(**PLAN)["products"] == []
    assert latest(shop) is None
    assert shop.post("product-searches", {"words": "x"}).status_code == 422
    started = shop.post("product-searches", {"words": "cotton t-shirt", "max_quantity": 50})
    assert started.status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded"
    found = latest(shop)
    assert {r["marketplace"] for r in found["results"]} == {"alibaba"}
    assert "Cotton t-shirt, printed to order" not in [r["title"] for r in found["results"]]
    shirt = next(r for r in found["results"] if r["title"] == "Oversized cotton t-shirt")
    assert (shirt["cost_minor"], shirt["cost_currency"]) == (246, "USD")
    assert shirt["cost_in_store_currency"] == 246 and shirt["suggested_price_minor"] == 738
    assert not shirt["added"]

    address = f"product-searches/{found['id']}/add"
    choice = {"marketplace": "alibaba", "listing_id": shirt["listing_id"], "category": "Candles"}
    assert shop.post(address, {**choice, "listing_id": "other"}).status_code == 404
    assert shop.post(address, choice).status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded"
    [product] = shop.catalog()["products"]
    assert product["price_minor"] == 800  # raised to the bottom of the planned range
    assert product["needs_size"] and not product["approved"]
    assert latest(shop)["results"] and any(r["added"] for r in latest(shop)["results"])


def test_filters(shop: Shop) -> None:
    shop.make_products(**PLAN)
    body = {"words": "candle", "highest_price_minor": 200}
    refused = shop.post("product-searches", {**body, "marketplaces": ["1688"]})
    assert refused.status_code == 422  # only Alibaba is searched
    shop.post("product-searches", body)
    shop.work(StandInModel())
    titles = [r["title"] for r in latest(shop)["results"]]
    assert sorted(titles) == [
        "Hand-rolled honeycomb candle", "Taper candle pair", "Tea light candles, box of 12",
    ]  # fmt: skip


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_searching_with_a_photo(shop: Shop, kind: str) -> None:
    shop.make_products(**PLAN)
    assert send_photo(shop, photo(kind)).status_code == 202
    [kept] = shop.records("search_photos")
    assert SECRET.encode() not in kept["data"]
    with Image.open(io.BytesIO(kept["data"])) as clean:
        assert clean.format == "JPEG" and not clean.getexif()
    left = kept["expires_at"].replace(tzinfo=UTC) - datetime.now(UTC)
    assert timedelta(hours=23) < left <= timedelta(hours=24)
    assert shop.work(StandInModel())["status"] == "succeeded"
    found = latest(shop)
    assert found["by_photo"]
    assert {r["marketplace"] for r in found["results"]} == {"alibaba"}


def test_unsuitable_photos_are_refused_before_anything_is_sent(shop: Shop) -> None:
    shop.make_products(**PLAN)
    jobs = len(shop.records("jobs"))
    bad = [b"", b"GIF89a....", photo()[:900], photo(size=(20, 20)), b"x" * (MOST_BYTES + 1)]
    for data in bad:
        refused = send_photo(shop, data)
        assert refused.status_code == 422, data[:10]
        assert refused.json()["error"]["fields"]["photo"]
    assert send_photo(shop, photo(), marketplaces="ebay").status_code == 422
    assert shop.records("search_photos") == [] and len(shop.records("jobs")) == jobs

    shop.post("product-searches", {"words": "candle"})
    assert send_photo(shop, photo()).json()["error"]["code"] == "job_running"
    assert shop.records("search_photos") == []


def test_the_photo_link_is_secret_and_stops_working(shop: Shop, monkeypatch: Any) -> None:
    class Outside(FakeSearch):
        """Like a real service, it gets a link and fetches the photo."""

        name = "apish"
        links: list[str] = []  # noqa: RUF012

        async def search_image(self, photo: Any, limit: Any) -> Any:
            self.links.append(photo.link)
            return await super().search_image(photo, limit)

    shop.make_products(**PLAN)
    shop.search = Outside()
    original = shop.services
    monkeypatch.setattr(shop, "services", lambda model: _public(original(model)))
    send_photo(shop, photo())
    assert shop.work(StandInModel())["status"] == "succeeded"
    [link] = shop.search.links
    base, token = link.rsplit("/", 1)
    assert base == "https://api.example/api/v1/search-photos" and len(token) > 40
    outside = TestClient(shop.app)
    outside.portal = shop.client.portal
    fetched = outside.get(f"/api/v1/search-photos/{token}")
    assert fetched.status_code == 200 and fetched.headers["content-type"] == "image/jpeg"
    assert outside.get("/api/v1/search-photos/guess").status_code == 404
    assert token not in str(shop.records("search_photos")) + str(shop.records("events"))

    async def age() -> None:
        old = {"$set": {"link_expires_at": datetime.now(UTC) - timedelta(seconds=1)}}
        await shop.db["search_photos"].update_one({"token_hash": hash_token(token)}, old)

    shop.call(age)
    assert outside.get(f"/api/v1/search-photos/{token}").status_code == 404


def _public(services: Any) -> Any:
    from dataclasses import replace

    return replace(services, public_api_url="https://api.example")


def test_photo_search_needs_a_public_address(shop: Shop) -> None:
    shop.make_products(**PLAN)
    settings = shop.app.state.settings
    shop.app.state.settings = settings.model_copy(update={"marketplace_provider": "apish"})
    page = shop.client.get(f"{shop.path}/product-searches").json()
    assert not page["photo_search"]
    assert send_photo(shop, photo()).json()["error"]["code"] == "photo_search_off"


def test_problems(shop: Shop) -> None:
    assert (
        shop.post("product-searches", {"words": "mug"}).json()["error"]["code"]
        == "plan_not_confirmed"
    )
    shop.make_products(**PLAN)
    shop.post("product-searches", {"words": "offline"})
    failed = shop.work(FakeModel("unused"))
    assert failed["error"]["code"] == "search_unavailable" and failed["error"]["work_saved"]
    shop.post("product-searches", {"words": "nothing"})
    assert shop.work(FakeModel("unused"))["status"] == "succeeded"
    assert latest(shop)["results"] == []


def test_searches_are_private(shop: Shop, app: FastAPI, checkpoints: Any) -> None:
    shop.make_products(**PLAN)
    shop.post("product-searches", {"words": "candle"})
    shop.work(StandInModel())
    found = latest(shop)
    visitor = TestClient(app, headers={"Origin": ORIGIN})
    visitor.portal = shop.client.portal
    assert visitor.get(f"{shop.path}/product-searches").status_code == 401
    other = Shop(app, visitor, checkpoints, "other@example.com")
    other.submit()
    assert latest(other) is None
    for path in (shop.path, other.path):
        assert visitor.get(f"{path}/product-searches/{found['id']}").status_code == 404
