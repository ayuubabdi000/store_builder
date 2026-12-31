"""Stock, the week, and switching emails off (013, story 5, FR-1225 to FR-1228)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import AccessData, MailChoiceData
from store_builder.mail.kinds import KINDS
from store_builder.mail.owners import THERE, week_mail
from store_builder.mail.texts import STOCK, STOP, WEEK
from tests.integration.test_accounts import browser
from tests.integration.test_helpers import join
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_real_orders import pieces
from tests.letters import Mailbox
from tests.real import go_real, order_now
from tests.shop import API, Shop

OWNER, HELPER = "owner@example.com", "hibo@example.com"
ON = {"orders": True, "stock": True, "week": False}


@pytest.fixture
def post(shop: Shop, products: list[dict], tmp_path: Path) -> Mailbox:
    go_real(shop)
    shop.app.state.settings.mail_provider = "pretend"
    return Mailbox(shop.app, shop.client, tmp_path)


def soon(shop: Shop, **more: Any) -> None:
    """The waiting time is over."""

    async def go() -> None:
        change = {"$set": {"next_at": datetime.now(UTC), **more}}
        await shop.db["messages"].update_many({"state": "waiting"}, change)

    shop.call(go)


def about(post: Mailbox, kind: str, to: str = OWNER) -> list[dict[str, str]]:
    return [one for one in post.letters(to) if one["kind"] == kind]


def refill(shop: Shop, product: dict, quantity: int) -> None:
    async def go() -> None:
        await shop.db["stock"].update_many({}, {"$set": {"quantity": quantity}})

    shop.call(go)


def test_one_email_about_stock_a_day(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    pieces(shop, products[0], 6)
    order_now(shop, shopper, products[0], 2)
    soon(shop)
    assert about(post, "stock") == []  # 4 are enough, so nothing is said
    order_now(shop, shopper, products[0], 1)
    [waiting] = shop.records("messages", {"kind": "stock", "state": "waiting"})
    assert waiting["next_at"] - datetime.now(UTC) > timedelta(minutes=9)  # others can join
    soon(shop)
    [letter] = about(post, "stock")
    assert letter["subject"] == "Bee & Co: 1 product is running out"
    assert f"{products[0]['name']}: 3 left" in letter["text"]
    assert f"{shop.path[7:]}/stock" in letter["text"]
    # Sold out on the same day: not today any more, but tomorrow.
    order_now(shop, shopper, products[0], 3)
    [next_one] = shop.records("messages", {"kind": "stock", "state": "waiting"})
    assert next_one["next_at"].date() == (datetime.now(UTC) + timedelta(days=1)).date()
    soon(shop)
    assert f"{products[0]['name']}: Sold out" in about(post, "stock")[1]["text"]


def test_the_same_is_told_once_until_it_was_filled_up(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    pieces(shop, products[0], 4)
    order_now(shop, shopper, products[0], 1)
    soon(shop)
    assert len(about(post, "stock")) == 1

    async def days_later() -> None:
        old = datetime.now(UTC) - timedelta(days=3)
        await shop.db["stores"].update_one({}, {"$set": {"stock_told.0.day": old}})
        await shop.db["messages"].delete_many({"kind": "stock"})

    shop.call(days_later)
    order_now(shop, shopper, products[0], 1)  # 2 left: still low
    soon(shop)
    assert len(about(post, "stock")) == 1
    refill(shop, products[0], 9)
    order_now(shop, shopper, products[0], 1)
    soon(shop)
    post.deliver()  # it looks, and forgets
    refill(shop, products[0], 4)
    order_now(shop, shopper, products[0], 1)
    soon(shop)
    assert len(about(post, "stock")) == 2


def test_who_gets_what(
    app: FastAPI, shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    for_goods = join(app, shop, products=True)
    for_orders = join(app, shop, "ali@example.com", orders=True)
    assert for_goods.get(f"{shop.path}/emails").json()["offered"] == ["stock"]
    assert for_orders.get(f"{shop.path}/emails").json()["offered"] == ["orders", "week"]
    pieces(shop, products[0], 2)
    order_now(shop, shopper, products[0], 1)
    soon(shop)
    assert len(about(post, "stock")) == len(about(post, "stock", HELPER)) == 1
    assert about(post, "stock", "ali@example.com") == []
    assert about(post, "new_order", HELPER) == []


def test_choosing(
    app: FastAPI, shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    seen = shop.client.get(f"{shop.path}/emails").json()
    assert {name: seen[name] for name in ON} == ON and seen["mail"] is True
    helper = join(app, shop, orders=True)
    saved = shop.client.put(f"{shop.path}/emails", json={**ON, "orders": False})
    assert saved.status_code == 200 and saved.json()["orders"] is False
    assert helper.get(f"{shop.path}/emails").json()["orders"] is True  # only for this person
    order_now(shop, shopper, products[0])
    assert about(post, "new_order") == [] and len(about(post, "new_order", HELPER)) == 1
    assert shop.client.put(f"{shop.path}/emails", json={**ON, "safety": False}).status_code == 422
    stranger = browser(app, shop.client)
    assert stranger.get(f"{shop.path}/emails").status_code == 401


def key_of(letter: dict[str, str]) -> tuple[str, str]:
    [word] = [word for word in letter["text"].split() if "/emails/stop#" in word]
    key, _, what = word.partition("#")[2].partition(".")
    return key, what


def test_the_link_for_leaving(
    app: FastAPI, shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    order_now(shop, shopper, products[0])
    [letter] = about(post, "new_order")
    key, what = key_of(letter)
    assert what == "orders" and "/emails/stop#" in letter["html"]
    stranger = browser(app, shop.client)
    way = f"{API}/mail/stop"
    assert stranger.get(way).status_code == 405  # opening it changes nothing
    for wrong in ({"key": "0" * 32, "what": "orders"}, {"key": key, "what": "safety"}):
        assert stranger.post(way, json=wrong).status_code in (410, 422)
    assert shop.client.get(f"{shop.path}/emails").json()["orders"] is True
    assert stranger.post(way, json={"key": key, "what": what}).status_code == 204
    seen = shop.client.get(f"{shop.path}/emails").json()
    assert {name: seen[name] for name in ON} == {**ON, "orders": False}
    order_now(shop, shopper, products[0])
    assert len(about(post, "new_order")) == 1


def test_what_cannot_be_switched_off() -> None:
    optional = {name for name, one in KINDS.items() if one.choice}
    assert optional == {"new_order", "new_orders", "stock", "week"}


def monday() -> datetime:
    """The last one, at 8:30 in Mogadishu."""
    now = datetime.now(UTC)
    begin = now.replace(hour=5, minute=30, second=0, microsecond=0)
    return begin - timedelta(days=now.weekday())


def week(shop: Shop, post: Mailbox, now: datetime) -> Any:
    """What the email of this Monday says."""

    async def go() -> Any:
        await MailChoiceData(shop.db).ask_for_the_week(now)
        once = {"$regex": f"^week/.*/{now:%Y%m%d}$"}
        message = await shop.db["messages"].find_one({"once": once})
        if message is None:
            return None
        return await week_mail(AccessData(shop.db), message, shop.app.state.settings, now)

    return shop.call(go)


def test_the_week(shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox) -> None:
    now = monday()
    assert week(shop, post, now) is None  # nobody asked for it
    shop.client.put(f"{shop.path}/emails", json={**ON, "week": True})
    assert week(shop, post, now) is None  # a quiet week
    order_now(shop, shopper, products[0], 2)
    order_now(shop, shopper, products[0], 1)
    midnight = now.astimezone(THERE).replace(hour=0, minute=0)

    async def when() -> None:
        paid = {"payment.confirmed_at": now, "step": "to_deliver"}
        last = {"created_at": midnight - timedelta(minutes=1), **paid}  # still on Sunday
        await shop.db["orders"].update_one({"number": 1}, {"$set": last})
        today = {"created_at": midnight + timedelta(minutes=1), **paid}  # already Monday
        await shop.db["orders"].update_one({"number": 2}, {"$set": today})

    shop.call(when)
    letter = week(shop, post, now)
    assert letter.subject == "Bee & Co: your last week"
    [order] = shop.records("orders", {"number": 1})
    total = f"${order['total_minor'] / 100:.2f}".removesuffix(".00")
    assert "Orders: 1 (the week before: 0)" in letter.text and f"Sales: {total}" in letter.text
    assert f"Sold most: {products[0]['name']}, 2" in letter.text
    assert week(shop, post, now) is not None  # asking twice is one message
    assert len(shop.records("messages", {"kind": "week"})) == 1

    async def a_day_late() -> Any:
        message = await shop.db["messages"].find_one({"kind": "week"})
        assert message
        later = now + timedelta(days=1)
        return await week_mail(AccessData(shop.db), message, shop.app.state.settings, later)

    assert shop.call(a_day_late) is None


def test_both_languages_say_the_same() -> None:
    for texts in (STOCK, WEEK):
        assert texts["en"].keys() == texts["so"].keys()
    assert "{link}" in STOP["en"] and "{link}" in STOP["so"]
