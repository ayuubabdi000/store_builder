"""Emails of a store: its logo, the receipt, and answers to its owner (013, story 6)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import io
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from tests.integration.test_order_steps import done, go
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_own_way import png
from tests.letters import Mailbox
from tests.real import CONTACT, go_real, order_now, send
from tests.shop import Shop

ME = "amina@example.com"


@pytest.fixture
def post(shop: Shop, products: list[dict], tmp_path: Path) -> Mailbox:
    go_real(shop)
    return Mailbox(shop.app, shop.client, tmp_path)


def logo(shop: Shop) -> None:
    shop.client.post(f"{shop.path}/own/photos-allowed")
    drawn = png(Image.new("RGBA", (900, 300), "#a33030"))
    saved = shop.client.put(f"{shop.path}/logo", content=drawn)
    assert saved.status_code == 200, saved.text


def test_name_logo_and_answers(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    order_now(shop, shopper, products[0], email=ME)
    [first] = post.letters(ME)
    assert first["sender"] == "Bee & Co through Store Builder"
    assert first["answers_to"] == CONTACT["email"] and "logo.png" not in first["html"]
    logo(shop)
    order_now(shop, shopper, products[0], email=ME)
    assert "http://bee.shops.localhost:8003/-/logo.png" in post.letters(ME)[-1]["html"]


def test_the_logo_as_png(shop: Shop, shopper: Shopper, post: Mailbox) -> None:
    assert shopper.client.get("/-/logo.png").status_code == 404  # there is none
    logo(shop)
    answer = shopper.client.get("/-/logo.png")
    assert answer.status_code == 200 and answer.headers["content-type"] == "image/png"
    assert answer.headers["cross-origin-resource-policy"] == "cross-origin"
    with Image.open(io.BytesIO(answer.content)) as picture:
        assert picture.format == "PNG" and picture.width <= 400

    async def close() -> None:
        await shop.db["stores"].update_one({}, {"$set": {"closed_for": ["owner"]}})

    shop.call(close)
    assert shopper.client.get("/-/logo.png").status_code == 404


def test_the_receipt_comes_once(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    place = order_now(shop, shopper, products[0], email=ME)
    send(shopper, place, {"do": "paid", "reference": "AB12345"})
    done(go(shop, "to_deliver"))
    done(go(shop, "on_the_way"))
    letters = post.letters(ME)
    assert ["Receipt 1" in one["text"] for one in letters] == [False, False, True, False]
    page = shopper.client.get(f"{place}/receipt/1").text
    [receipt] = shop.records("receipts")
    total = f"${receipt['total_minor'] / 100:.2f}".removesuffix(".00")
    assert total in page and f"Total: {total}" in letters[2]["text"]


def test_cash_has_it_at_the_end(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    order_now(shop, shopper, products[0], pay="cash", email=ME)
    done(go(shop, "on_the_way"))
    done(go(shop, "delivered", paid=True))
    assert ["Receipt 1" in one["text"] for one in post.letters(ME)] == [False, False, True]
