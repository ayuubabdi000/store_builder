"""Newsletters, and the locks that keep them closed (013, story 7, FR-1234 to FR-1238)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from store_builder.core.database import NewsData, StoreData
from store_builder.mail.lettr import LettrMail
from store_builder.mail.news import MOST_READERS, ask_reader
from store_builder.mail.texts import NEWS
from tests.fakes.lettr import KEY, FakeLettr
from tests.integration.test_helpers import join
from tests.integration.test_mail_reports import WORD, event, report
from tests.integration.test_operator import OP, boss, inside, secret
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.letters import Mailbox
from tests.real import details, go_real, order_now, send
from tests.shop import Shop

ME = "amina@example.com"
TEXT = {
    "subject": "New dresses",
    "text": "They are here.\n\nCome to https://evil.example <b>now</b>",
}


def unlock(shop: Shop, *, setting: bool = True, allowed: bool = True) -> None:
    shop.app.state.settings.newsletters = "on" if setting else "off"
    shop.app.state.settings.mail_provider = "pretend"

    async def go() -> None:
        change = {"$set": {"news": "allowed"}} if allowed else {"$unset": {"news": 1}}
        await shop.db["stores"].update_one({}, change)

    shop.call(go)


@pytest.fixture
def post(shop: Shop, gateway: Any, products: list[dict], tmp_path: Path) -> Mailbox:
    go_real(shop)
    unlock(shop)
    return Mailbox(shop.app, shop.client, tmp_path)


def news(post: Mailbox, to: str = ME) -> list[dict[str, str]]:
    return [one for one in post.letters(to) if one["kind"] in ("news", "news_confirm")]


def key_in(letter: dict[str, str]) -> str:
    [word] = {one for one in letter["text"].split() if "/-/news/" in one}
    return "/-/news/" + word.rpartition("/")[2]


def readers(shop: Shop, count: int, name: str = "r") -> None:
    async def go() -> None:
        store = await shop.db["stores"].find_one({})
        assert store
        base = {"store_id": store["_id"], "state": "reads", "words": "1/en"}
        now = datetime.now(UTC)
        await shop.db["readers"].insert_many(
            [
                {
                    "_id": uuid4(),
                    **base,
                    "email": f"{name}{n}@example.com",
                    "asked_at": now,
                    "agreed_at": now,
                    "stop_key": uuid4().hex,
                }
                for n in range(count)
            ]
        )

    shop.call(go)


def written(shop: Shop) -> str:
    made = shop.client.post(f"{shop.path}/newsletters", json=TEXT)
    assert made.status_code == 201, made.text
    return str(made.json()["newsletters"][0]["id"])


@pytest.mark.parametrize(("setting", "allowed"), [(False, True), (True, False), (False, False)])
def test_two_locks(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox, setting: bool, allowed: bool
) -> None:
    """Without both, nobody sees anything of it, and no tick that was sent anyway counts."""
    unlock(shop, setting=setting, allowed=allowed)
    shopper.put(products[0])
    assert 'name="news"' not in shopper.client.get("/-/order").text
    order_now(shop, shopper, products[0], email=ME, news="yes")
    assert shop.records("readers") == [] and news(post) == []
    for method, path in (("GET", "newsletters"), ("POST", "newsletters"), ("GET", "readers")):
        answer = shop.client.request(method, f"{shop.path}/{path}", json=TEXT)
        assert answer.status_code == 404, path
    assert shop.client.get(f"{shop.path}/emails").json()["newsletters"] is False


def test_from_the_tick_to_leaving(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox
) -> None:
    shopper.put(products[0])
    form = shopper.client.get("/-/order").text
    assert 'name="news" value="yes">' in form  # empty at the beginning
    order_now(shop, shopper, products[0], email=ME)
    assert shop.records("readers") == []  # without the tick, nothing
    missing = send(shopper, "/-/order", {**details(shop), "news": "yes", "do": "check"})
    assert shopper.put(products[0]).status_code == 200
    missing = send(shopper, "/-/order", {**details(shop), "news": "yes", "do": "check"})
    assert missing.status_code == 422 and "do not choose the news" in missing.text

    order_now(shop, shopper, products[0], email=ME, news="yes")
    [reader] = shop.records("readers")
    assert (reader["state"], reader["words"]) == ("asked", "1/en")
    assert timedelta(days=6) < reader["over_at"] - datetime.now(UTC) <= timedelta(days=7)
    [asked] = news(post)
    assert "do you want its newsletter" in asked["subject"] and asked["news"] == ""
    order_now(shop, shopper, products[0], email=ME, news="yes")
    assert len(news(post)) == 1  # never asked twice

    # Before the yes, nothing is sent.
    number = written(shop)
    refused = shop.client.post(f"{shop.path}/newsletters/{number}/send")
    assert refused.json()["error"]["code"] == "no_readers"
    page = key_in(asked)
    assert "Do you want emails" in shopper.client.get(page).text
    assert shop.records("readers")[0]["state"] == "asked"  # opening it changes nothing
    assert "Thank you" in send(shopper, page, {"do": "yes"}).text
    [reader] = shop.records("readers")
    assert reader["state"] == "reads" and "agreed_at" in reader and "over_at" not in reader

    sent = shop.client.post(f"{shop.path}/newsletters/{number}/send")
    assert sent.status_code == 200 and sent.json()["newsletters"][0]["state"] == "sending"
    letter = news(post)[1]
    assert letter["subject"] == "Bee & Co: New dresses" and letter["news"]
    # Words only: the link of an owner is no link.
    assert "https://evil" not in letter["html"] and "<b>now" not in letter["html"]
    assert "because you asked Bee & Co for it" in letter["text"]
    seen = shop.client.get(f"{shop.path}/newsletters").json()["newsletters"][0]
    assert (seen["state"], seen["to"], seen["waiting"]) == ("sent", 1, 0)

    leave = key_in(letter)
    assert "Stop them now" in shopper.client.get(leave).text
    assert "Done" in send(shopper, leave, {"do": "stop"}).text
    assert shop.records("readers") == []
    assert shopper.client.get(leave).status_code == 410
    again = written(shop)
    assert shop.client.post(f"{shop.path}/newsletters/{again}/send").status_code == 409


def test_at_most_four_in_30_days(shop: Shop, post: Mailbox) -> None:
    readers(shop, 1)
    for _ in range(4):
        assert shop.client.post(f"{shop.path}/newsletters/{written(shop)}/send").status_code == 200
    fifth = written(shop)
    refused = shop.client.post(f"{shop.path}/newsletters/{fifth}/send")
    assert refused.json()["error"]["code"] == "too_many_newsletters"
    assert shop.client.get(f"{shop.path}/newsletters").json()["left"] == 0

    async def a_month_later() -> None:
        old = {"$set": {"sent_at": datetime.now(UTC) - timedelta(days=31)}}
        await shop.db["newsletters"].update_many({"sent_at": {"$exists": True}}, old)

    shop.call(a_month_later)
    assert shop.client.post(f"{shop.path}/newsletters/{fifth}/send").status_code == 200
    twice = shop.client.post(f"{shop.path}/newsletters/{fifth}/send")
    assert twice.status_code == 404  # it is no draft any more


def test_half_of_a_day(shop: Shop, post: Mailbox) -> None:
    """With 10 a day, 5 go out, and an order still does. The others wait, also for weeks."""
    lettr = FakeLettr()
    settings = shop.app.state.settings
    settings.mail_provider, settings.mail_per_day, settings.mail_per_month = "lettr", 10, 0
    post.mail = LettrMail(KEY, "Store Builder <hello@store.example>", lettr)
    readers(shop, 8)

    async def fresh() -> None:
        await shop.db["mail_days"].delete_many({})
        await shop.db["messages"].delete_many({})

    shop.call(fresh)
    number = written(shop)
    page = shop.client.post(f"{shop.path}/newsletters/{number}/send").json()
    assert page["days"] == 2
    post.deliver()
    assert len(lettr.asked) == 5 and {one["tag"] for one in lettr.asked} == {"news"}
    first = lettr.asked[0]
    assert first["options"]["transactional"] is False  # so mailboxes show a button for leaving
    assert (
        first["headers"]["List-Id"].startswith("<") and first["options"]["open_tracking"] is False
    )
    left = shop.client.get(f"{shop.path}/newsletters").json()["newsletters"][0]
    assert (left["state"], left["waiting"]) == ("sending", 3)

    async def later() -> None:
        back = timedelta(days=20)
        for one in await shop.db["messages"].find({"state": "waiting"}).to_list():
            change = {"$set": {"created_at": one["created_at"] - back}}
            await shop.db["messages"].update_one({"_id": one["_id"]}, change)
        await shop.db["mail_days"].delete_many({})

    shop.call(later)
    post.deliver()
    assert len(lettr.asked) == 8


def test_stopping_and_closing_a_lock(shop: Shop, post: Mailbox) -> None:
    readers(shop, 3)
    number = written(shop)
    shop.client.post(f"{shop.path}/newsletters/{number}/send")
    stopped = shop.client.delete(f"{shop.path}/newsletters/{number}").json()["newsletters"][0]
    assert stopped["state"] == "stopped" and stopped["waiting"] == 0
    second = written(shop)
    shop.client.post(f"{shop.path}/newsletters/{second}/send")
    unlock(shop, setting=False)
    assert news(post, "r0@example.com") == []


def test_too_many_complaints(shop: Shop, post: Mailbox, inside: Any) -> None:
    lettr = FakeLettr()
    settings = shop.app.state.settings
    settings.mail_provider, settings.mail_per_day, settings.mail_per_month = "lettr", 0, 0
    settings.mail_reports_password = SecretStr(WORD)
    post.mail = LettrMail(KEY, "Store Builder <hello@store.example>", lettr)
    readers(shop, 5)
    post.deliver()
    lettr.asked.clear()
    shop.client.post(f"{shop.path}/newsletters/{written(shop)}/send")
    post.deliver()
    assert len(lettr.asked) == 5
    for at in range(3):
        allowed = shop.client.get(f"{shop.path}/newsletters").status_code
        assert allowed == 200, at
        assert report(shop.client, event(lettr, "spam_complaint", at)) == 200
    assert shop.client.get(f"{shop.path}/newsletters").status_code == 404
    assert len(shop.records("readers")) == 2  # who complained is off the list
    listed = inside.client.get(f"{OP}/mail").json()["news_stores"]
    assert listed == [{"address": "bee", "state": "stopped"}]
    # The operator decides. And somebody leaves with the button of their mailbox.
    body = {"address": "https://bee.shops.example", "decision": "allowed"}
    assert inside.post(f"{OP}/newsletters", body).status_code == 204
    assert shop.client.get(f"{shop.path}/newsletters").status_code == 200
    report(shop.client, event(lettr, "list_unsubscribe", 3, rcpt_to="x@example.com"))
    assert len(shop.records("readers")) == 2
    report(shop.client, event(lettr, "list_unsubscribe", 3))
    assert len(shop.records("readers")) == 1


def test_a_list_belongs_to_one_store(
    app: FastAPI, shop: Shop, post: Mailbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    readers(shop, 1)
    [mine] = shop.records("readers")
    helper = join(app, shop, orders=True, products=True)
    assert helper.get(f"{shop.path}/readers").status_code in (403, 404)

    async def elsewhere() -> Any:
        other = StoreData(shop.db, uuid4())
        assert await NewsData(shop.db).by_key(other.store_id, mine["stop_key"]) is None
        monkeypatch.setattr("store_builder.mail.news.MOST_READERS", 1)
        here = StoreData(shop.db, mine["store_id"])
        await ask_reader(here, "more@example.com", "en")  # the list is full
        return await here.find("readers", {})

    assert len(shop.call(elsewhere)) == 1 and MOST_READERS == 2_000
    listed = shop.client.get(f"{shop.path}/readers").json()
    assert [one["email"] for one in listed] == ["r0@example.com"]
    assert shop.client.delete(f"{shop.path}/readers/{listed[0]['id']}").status_code == 204
    assert shop.records("readers") == []


def test_both_languages_say_the_same() -> None:
    assert NEWS["en"].keys() == NEWS["so"].keys()
