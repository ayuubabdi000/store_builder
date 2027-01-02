"""An email for each new order (013, story 2, FR-1209, FR-1210)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI

from store_builder.core.database import RetentionData
from store_builder.mail.texts import ORDERS
from tests.integration.test_helpers import join
from tests.integration.test_order_steps import done, go
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.letters import Mailbox
from tests.real import go_real, order_now, real_orders
from tests.shop import Shop

OWNER, HELPER = "owner@example.com", "hibo@example.com"
KINDS = {"kind": {"$in": ["new_order", "new_orders"]}}


@pytest.fixture
def post(shop: Shop, products: list[dict], tmp_path: Path) -> Mailbox:
    go_real(shop)
    return Mailbox(shop.app, shop.client, tmp_path)


def about_orders(post: Mailbox, to: str = OWNER) -> list[dict[str, str]]:
    return [one for one in post.letters(to) if one["kind"].startswith("new_order")]


def choose(shop: Shop, who: str, **wanted: bool) -> None:
    async def save() -> None:
        [user, store] = [
            await shop.db["users"].find_one({"email": who}),
            await shop.db["stores"].find_one({}),
        ]
        record = {"orders": True, "stock": True, "week": False, **wanted}
        here = {"store_id": store["_id"], "user_id": user["_id"]}
        new = {"_id": uuid4(), "stop_key": uuid4().hex}
        change = {"$set": record, "$setOnInsert": new}
        await shop.db["mail_choices"].update_one(here, change, upsert=True)

    shop.call(save)


def test_one_email_that_leads_to_the_order(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    order_now(shop, shopper, products[0], 2, email="amina@example.com")
    [waiting] = shop.records("messages", KINDS)
    assert "email" not in waiting and waiting["rank"] == 2  # only numbers wait
    [letter] = about_orders(post)
    [order] = real_orders(shop)
    total = f"${order['total_minor'] / 100:.2f}".removesuffix(".00")
    assert letter["subject"] == f"Bee & Co: new order 1, {total}"
    for words in (f"2 x {products[0]['name']}", total, "EVC Plus", f"{shop.path[7:]}/orders/1"):
        assert words in letter["text"], words
    # Nothing about the shopper, and not even the link that is only theirs (FR-1210).
    for secret in ("Amina", "Yusuf", "7654321", "market", "green door", "amina@", "/-/order/"):
        assert secret not in repr(letter), secret
    assert len(about_orders(post)) == 1


def test_cash_and_what_happened_meanwhile(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    order_now(shop, shopper, products[0], pay="cash")
    assert "in cash" in about_orders(post)[0]["text"]
    order_now(shop, shopper, products[0])
    done(go(shop, "canceled", 2))  # before the email went out
    assert "canceled already" in about_orders(post)[1]["text"]


def test_a_test_order_brings_nothing(
    shop: Shop, shopper: Shopper, products: list[dict], tmp_path: Path
) -> None:
    shopper.put(products[0])
    assert shopper.order().status_code == 201
    assert shop.records("messages", KINDS) == []


def test_helpers_for_orders(
    app: FastAPI, shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    join(app, shop, orders=True)
    join(app, shop, "goods@example.com", products=True)
    order_now(shop, shopper, products[0])
    assert len(about_orders(post)) == len(about_orders(post, HELPER)) == 1
    assert about_orders(post, "goods@example.com") == []
    # Whoever does not want them, or does not help any more, gets none.
    choose(shop, OWNER, orders=False)
    order_now(shop, shopper, products[0])
    [one] = shop.client.get(f"{shop.path}/helpers").json()["helpers"][:1]
    assert shop.client.delete(f"{shop.path}/helpers/{one['id']}").status_code < 300
    assert len(about_orders(post)) == 1 and len(about_orders(post, HELPER)) == 1


def test_from_the_eleventh_in_an_hour_together(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    monkeypatch.setattr("store_builder.core.database.ALONE", 2)
    now = datetime.now(UTC)
    if now.minute == 59:
        pytest.skip("the hour ends during this test")
    for _ in range(5):
        order_now(shop, shopper, products[0])
    assert len(about_orders(post)) == 2
    [rest] = shop.records("messages", {"kind": "new_orders"})
    assert rest["next_at"] == now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)

    async def later() -> None:
        await shop.db["messages"].update_many({}, {"$set": {"next_at": now}})

    shop.call(later)
    together = about_orders(post)[2]
    assert together["subject"] == "Bee & Co: 3 more new orders"
    assert all(f"Order {number}:" in together["text"] for number in (3, 4, 5))
    assert "Order 2:" not in together["text"] and "Amina" not in repr(together)
    order_now(shop, shopper, products[0])  # one more in the same hour, after that email
    assert len(about_orders(post)) == 3


def test_an_order_that_fails_brings_no_email(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """Both are saved in one change."""

    def broken(*_: Any) -> list[Any]:
        raise RuntimeError("something else went wrong")

    monkeypatch.setattr("store_builder.commerce.orders._events", broken)
    with pytest.raises(RuntimeError):
        order_now(shop, shopper, products[0])
    assert real_orders(shop) == [] and shop.records("messages", KINDS) == []


def test_both_languages_say_the_same() -> None:
    def places(text: str) -> list[str]:
        return sorted(re.findall(r"\{\w+\}", text))

    assert ORDERS["en"].keys() == ORDERS["so"].keys()
    for name, text in ORDERS["en"].items():
        assert places(text) == places(ORDERS["so"][name]), name


def test_in_somali(shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox) -> None:
    async def change() -> None:
        await shop.db["users"].update_one({"email": OWNER}, {"$set": {"language": "so"}})

    shop.call(change)
    order_now(shop, shopper, products[0])
    [letter] = about_orders(post)
    assert "dalab cusub" in letter["subject"] and "{" not in letter["text"] + letter["subject"]


def test_nothing_old_when_a_service_begins(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    order_now(shop, shopper, products[0])
    shop.call(RetentionData(shop.db).drop_order_messages)
    assert shop.records("messages", KINDS) == []
