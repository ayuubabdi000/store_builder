"""Following, canceling, and reporting an order, and its messages (Story 8, FR-422 to FR-426)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from store_builder.commerce.ending import end_unpaid_orders
from store_builder.core.database import DatabaseUnavailable, OperatorData, RetentionData
from tests.integration.test_order_steps import done, go, reads, see
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_real_orders import left, pieces
from tests.letters import Mailbox
from tests.real import go_real, order_now, real_orders, selling, send
from tests.shop import Shop

ME = "amina@example.com"


def close(shop: Shop, *reasons: str) -> None:
    async def change() -> None:
        await shop.db["stores"].update_one({}, {"$set": {"closed_for": list(reasons)}})

    shop.call(change)


def test_saving_the_page(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    page = shopper.client.get(place).text
    whole = f"http://bee.shops.localhost:8003{place}"
    assert f'value="{whole}" readonly' in page
    [link] = re.findall(r'href="(https://wa\.me/\?text=[^"]+)"', page)
    assert place.rpartition("/")[2] in link  # the shopper presses send themselves
    assert "<script" not in page


def test_canceling_before_paying(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    pieces(shop, products[0], 5)
    place = order_now(shop, shopper, products[0], 2)
    assert left(shop) == 3 and "Cancel this order" in reads(shopper, place)
    for _ in range(2):  # pressed twice
        assert send(shopper, place, {"do": "cancel"}).status_code == 303
    [order] = real_orders(shop)
    assert order["step"] == order["state"] == "canceled" and left(shop) == 5
    assert "pay_until" not in order and order["steps"][-1]["by"] == "shopper"
    assert timedelta(days=29) < order["details_until"] - datetime.now(UTC) < timedelta(days=31)
    page = reads(shopper, place)
    assert "This order is canceled" in page and "Yes, cancel it" not in page
    assert "061 234 5678" not in page
    # The owner cannot take up what the shopper has canceled.
    assert go(shop, "to_deliver").status_code == 409
    # Once a payment was reported, or with cash, only the owner can cancel.
    paid = order_now(shop, shopper, products[0])
    send(shopper, paid, {"do": "paid", "reference": "AB12345"})
    cash = order_now(shop, shopper, products[0], pay="cash")
    for one in (paid, cash):
        assert "Yes, cancel it" not in reads(shopper, one)
        send(shopper, one, {"do": "cancel"})
    assert [one["step"] for one in real_orders(shop)] == ["canceled", "to_check", "to_deliver"]
    strange = {"Origin": "https://evil.example"}
    assert send(shopper, cash, {"do": "cancel"}, headers=strange).status_code == 403


def test_the_owner_is_paid_in_another_way_now(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    warning = "The owner has changed how they are paid"
    assert warning not in reads(shopper, place)
    now = selling(shop)
    now["methods"][0]["number"] = "061 999 9999"
    body = {
        "methods": [{k: v for k, v in one.items() if v is not None} for one in now["methods"]],
        "password": "a long test password",
        "revision": now["revision"],
    }
    assert shop.client.put(f"{shop.path}/selling/methods", json=body).status_code == 200
    page = reads(shopper, place)
    assert warning in page and "061 234 5678" in page and "061 999 9999" not in page
    done(go(shop, "to_deliver"))
    assert warning not in reads(shopper, place)


@pytest.mark.parametrize("reason", ["owner", "operator", "deletion"])
def test_a_closed_store_still_answers_its_shoppers(
    shop: Shop, shopper: Shopper, products: list[dict], reason: str
) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    close(shop, reason)
    page = reads(shopper, place)
    # Nobody should pay now. Whoever has paid can say so, and reach the owner.
    assert "This store is closed at the moment" in page and "061 234 5678" not in page
    assert "a@example.com" in page and "tel:+252612345678" in page and "/-/contact" not in page
    assert send(shopper, place, {"do": "paid", "reference": "AB12345"}).status_code == 303
    assert see(shop)["real"]["step"] == "to_check"
    assert shopper.client.get("/-/order").status_code == 404
    close(shop)
    assert "This store is closed" not in reads(shopper, place)


def test_reporting_an_order(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    done(go(shop, "to_deliver", note="Thank you, Amina"))
    wrong = send(shopper, place, {"do": "report", "reason": "fraud", "text": ""})
    assert wrong.status_code == 422 and "<details open>" in wrong.text
    given = {"do": "report", "reason": "fraud", "text": "Nothing came.", "email": ""}
    thanks = send(shopper, place, given)
    assert thanks.status_code == 200 and "Your report has arrived" in thanks.text
    [report] = shop.records("reports")
    assert report["order_number"] == 1 and report["text"] == "Nothing came."
    [found] = shop.call(OperatorData(shop.db).reports)
    [seen] = found["reports"]
    assert seen["order"]["number"] == 1 and seen["order"]["paid"] is True
    assert [(one["step"], one["by"]) for one in seen["order"]["steps"]] == [
        ("to_pay", "shopper"),
        ("to_deliver", "owner"),
    ]
    # The operator learns nothing about the shopper.
    for word in ("Amina", "Yusuf", "7654321", "green door", "061 234"):
        assert word not in repr(found), word
    answers = [send(shopper, place, given).status_code for _ in range(6)]
    assert 429 in answers and len(shop.records("reports")) == 5


def test_one_message_for_each_step(
    shop: Shop, shopper: Shopper, products: list[dict], tmp_path: Path
) -> None:
    go_real(shop)
    post = Mailbox(shop.app, shop.client, tmp_path)
    place = order_now(shop, shopper, products[0], email=ME)
    # Neither the address nor the private link is kept while the message waits.
    waiting = shop.records("messages", {"kind": "order_step"})
    assert len(waiting) == 1 and ME not in repr(waiting)
    assert place.rpartition("/")[2] not in repr(waiting)
    [first] = post.letters(ME)
    assert first["subject"].startswith("Bee") and "Order 1. Pay $" in first["subject"]
    assert f"http://bee.shops.localhost:8003{place}" in first["text"]
    assert "Never send anybody your PIN" in first["text"]
    assert "061 234 5678" not in first["text"]  # whom to pay is only on the page
    send(shopper, place, {"do": "paid", "reference": "AB12345"})
    send(shopper, place, {"do": "paid", "reference": "AB12346"})  # a correction is no step
    done(go(shop, "to_pay", note="Is it right?"))
    assert "“Is it right?”" in post.letters(ME)[-1]["text"]
    done(go(shop, "to_deliver"))
    done(go(shop, "on_the_way"))
    done(go(shop, "delivered"))
    subjects = [one["subject"].partition("Order 1. ")[2] for one in post.letters(ME)]
    assert subjects[1:] == [
        "The owner is checking your payment", subjects[2], "Your order is being prepared",
        "On the way to Hodan", "Delivered",
    ]  # fmt: skip
    # Without an address, or once the details are gone, nobody is written to.
    order_now(shop, shopper, products[0])
    order_now(shop, shopper, products[0], email=ME)
    done(go(shop, "canceled", 3))
    assert shop.post("orders/3/forget").status_code == 204

    def written() -> int:
        return sum(ME in one.read_text("utf-8") for one in tmp_path.glob("*.json"))

    before = written()
    post.deliver()
    assert written() == before
    assert not shop.records("messages", {"kind": "order_step", "state": "waiting"})


def test_nobody_can_fill_a_mailbox(
    shop: Shop, shopper: Shopper, products: list[dict], tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    monkeypatch.setattr("store_builder.mail.sending.MOST_ABOUT_ORDERS", 2)
    go_real(shop)
    post = Mailbox(shop.app, shop.client, tmp_path)
    for _ in range(4):
        order_now(shop, shopper, products[0], email=ME)
    assert len(post.letters(ME)) == 2 and len(real_orders(shop)) == 4


def test_without_a_mail_service(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    order_now(shop, shopper, products[0], email=ME)

    async def one_look() -> None:
        looking = asyncio.create_task(
            end_unpaid_orders(RetentionData(shop.db), mail=False, pause=60)
        )
        await asyncio.sleep(0.5)
        looking.cancel()

    shop.call(one_look)
    # Nothing old is sent on the day that somebody connects a service.
    assert shop.records("messages", {"kind": "order_step"}) == []
    assert see(shop)["real"]["step"] == "to_pay"
