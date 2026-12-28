"""Help with an order, and giving something back (Story 9, FR-444 to FR-448, FR-427)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from store_builder.commerce.requests import promised
from store_builder.core.database import RetentionData
from tests.integration.test_order_steps import code, done, go, reads, see
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_real_orders import left, pieces
from tests.real import go_real, order_now, real_orders, selling, send
from tests.shop import Shop

DAMAGED = {"do": "help", "reason": "damaged", "item-0": "1", "text": "Broken in two."}
REASONS = ("not_arrived", "damaged", "wrong", "not_wanted")


def delivered(shop: Shop, shopper: Any, product: dict, quantity: int = 2, **more: Any) -> str:
    place = order_now(shop, shopper, product, quantity, **more)
    number = len(real_orders(shop))
    cash = more.get("pay") == "cash"
    if not cash:
        done(go(shop, "to_deliver", number))
    done(go(shop, "delivered", number, **({"paid": True} if cash else {})))
    return place


def move(shop: Shop, days: float, number: int = 1) -> None:
    """As if everything had happened earlier."""

    async def change() -> None:
        order = await shop.db["orders"].find_one({"number": number, "is_test": False})
        ago = timedelta(days=days)
        steps = [{**one, "at": one["at"] - ago} for one in order["steps"]]
        fields = {"steps": steps}
        for name in ("ended_at", "details_until"):
            if name in order:
                fields[name] = order[name] - ago
        await shop.db["orders"].update_one({"_id": order["_id"]}, {"$set": fields})

    shop.call(change)


def offered(shopper: Any, place: str) -> set[str]:
    page = shopper.client.get(place).text
    return {one for one in REASONS if f'name="reason" value="{one}"' in page}


def reply(shop: Shop, number: int = 1, **body: Any) -> Any:
    seen = see(shop, number)
    request = seen["real"]["requests"][-1]
    body = {"revision": seen["revision"], **body}
    return shop.post(f"orders/{number}/requests/{request['id']}", body)


def test_each_reason_has_its_time(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)  # returns within 14 days
    place = order_now(shop, shopper, products[0])
    assert offered(shopper, place) == set()
    done(go(shop, "to_deliver"))
    done(go(shop, "on_the_way"))  # it takes "1 day"
    assert offered(shopper, place) == set()
    move(shop, 1.1)
    assert offered(shopper, place) == {"not_arrived"}
    done(go(shop, "delivered"))
    assert offered(shopper, place) == set(REASONS)
    # What the owner changes later does not shorten what the shopper read before ordering.
    now = selling(shop)
    same = ("areas", "collect", "returns", "return_days", "pay_hours", "revision")
    body = {**{key: now[key] for key in same}, "return_days": 0}
    assert shop.client.put(f"{shop.path}/selling", json=body).status_code == 200
    move(shop, 13.9)
    assert offered(shopper, place) == set(REASONS)
    move(shop, 0.2)
    assert offered(shopper, place) == {"damaged", "wrong", "not_arrived"}
    late = {**DAMAGED, "reason": "not_wanted"}
    assert send(shopper, place, late).status_code == 422
    move(shop, 15.8)
    assert len(offered(shopper, place)) == 3
    move(shop, 0.2)  # more than 30 days
    assert offered(shopper, place) == set()
    assert send(shopper, place, DAMAGED).status_code == 422
    assert "requests" not in real_orders(shop)[0]


@pytest.mark.parametrize(
    ("time", "days"),
    [("1 day", 1), ("1 to 2 days", 2), ("", 1), ("tomorrow", 1), ("2 toddobaad", 14),
     ("3 hours", 0.125), ("24 saacadood", 1), ("999 weeks", 60)],
)  # fmt: skip
def test_the_promised_time(time: str, days: float) -> None:
    assert promised(time) == timedelta(days=days)


def test_a_damaged_product_is_paid_back(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    pieces(shop, products[0], 5)
    place = delivered(shop, shopper, products[0])
    price = products[0]["price_minor"]
    for wrong in ({"item-0": "3"}, {"item-0": "0"}, {"item-0": "x"}, {"item-7": "1"},
                  {"reason": "other"}, {"text": "x" * 501}):  # fmt: skip
        answer = send(shopper, place, {**DAMAGED, **wrong})
        assert answer.status_code == 422 and "<details open>" in answer.text, wrong
    assert send(shopper, place, DAMAGED).status_code == 303
    page = reads(shopper, place)
    assert "The owner has to answer now" in page and "Broken in two." in page
    # Only one at a time.
    assert offered(shopper, place) == set() and send(shopper, place, DAMAGED).status_code == 422
    listed = shop.client.get(f"{shop.path}/orders?step=requests").json()
    assert listed["waiting"]["requests"] == 1 and len(listed["orders"]) == 1
    [request] = see(shop)["real"]["requests"]
    assert request["reason"] == "damaged" and request["items"][0]["quantity"] == 1
    assert request["most_minor"] == price + 150  # one piece, and the delivery
    # The owner's yes. The money stands under "Money to return" in the same moment.
    too_much = reply(shop, do="accept", way="money", money_minor=price + 151)
    assert too_much.status_code == 422 and "money_minor" in too_much.json()["error"]["fields"]
    for wrong in ({"do": "accept"}, {"do": "accept", "way": "money"}, {"do": "refuse"}):
        assert reply(shop, **wrong).status_code == 422
    assert code(reply(shop, do="finish")) == "request_over"
    real = done(reply(shop, do="accept", way="money", money_minor=price, reply="Keep it."))
    assert real["to_return_minor"] == price and real["requests"][0]["state"] == "accepted"
    page = reads(shopper, place)
    assert "The owner said yes, and sends" in page and "Keep it." in page
    assert code(reply(shop, do="finish")) == "money_first"
    assert code(reply(shop, do="refuse", reply="No, sorry")) == "request_over"
    body = {"revision": see(shop)["revision"], "note": "By EVC Plus"}
    done(shop.post("orders/1/returned", body))
    assert "noted that" in reads(shopper, place)
    assert left(shop) == 3
    ended = done(reply(shop, do="finish", back_to_stock=True))
    assert ended["requests"][0]["state"] == "finished" and left(shop) == 4
    assert code(reply(shop, do="finish", back_to_stock=True)) == "request_over"
    assert left(shop) == 4
    # A second one, later: never more than what is left of the payment.
    assert send(shopper, place, {**DAMAGED, "item-0": "2"}).status_code == 303
    assert see(shop)["real"]["requests"][-1]["most_minor"] == price + 150
    real = done(reply(shop, do="accept", way="money", money_minor=price + 150))
    assert real["payment"]["returned_minor"] == price
    body = {"revision": see(shop)["revision"], "note": "The rest"}
    real = done(shop.post("orders/1/returned", body))
    assert real["payment"]["returned_minor"] == see(shop)["total_minor"]
    done(reply(shop, do="finish"))
    send(shopper, place, DAMAGED)
    assert see(shop)["real"]["requests"][-1]["most_minor"] == 0
    assert reply(shop, do="accept", way="money", money_minor=1).status_code == 422


def test_a_new_product_or_a_no(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    pieces(shop, products[0], 3)
    place = delivered(shop, shopper, products[0])
    assert left(shop) == 1
    send(shopper, place, {**DAMAGED, "item-0": "2"})
    assert code(reply(shop, do="accept", way="replace")) == "not_available"
    assert left(shop) == 1 and see(shop)["real"]["requests"][0]["state"] == "asked"
    done(reply(shop, do="refuse", reply="The picture shows it like this."))
    page = reads(shopper, place)
    assert "The owner said no." in page and "The picture shows it like this." in page
    assert "report this order" in page
    # The shopper can explain it better. The new piece is taken from the stock.
    send(shopper, place, DAMAGED)
    done(reply(shop, do="accept", way="replace", reply="Come by tomorrow."))
    assert left(shop) == 0 and "gives you a new product" in reads(shopper, place)
    done(reply(shop, do="finish"))
    for _ in range(3):
        assert send(shopper, place, DAMAGED).status_code == 303
        done(reply(shop, do="refuse", reply="No, sorry"))
    assert offered(shopper, place) == set()  # five in all


def test_cash_that_never_came(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0], pay="cash")
    done(go(shop, "delivered", paid=False))
    send(shopper, place, DAMAGED)
    assert see(shop)["real"]["requests"][0]["most_minor"] == 0
    refused = reply(shop, do="accept", way="money", money_minor=100)
    assert refused.status_code == 422 and "No money arrived" in refused.text


def test_what_does_not_arrive_and_is_canceled(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    total = see(shop)["total_minor"]
    done(go(shop, "to_deliver", arrived_minor=total + 200))
    body = {"revision": see(shop)["revision"], "note": "Too much"}
    done(shop.post("orders/1/returned", body))
    done(go(shop, "on_the_way"))
    move(shop, 2)
    assert send(shopper, place, {**DAMAGED, "reason": "not_arrived"}).status_code == 303
    # First an answer, and then the end of the order.
    assert see(shop)["real"]["choices"] == ["delivered", "to_deliver"]
    assert code(go(shop, "canceled")) == "step_not_allowed"
    done(reply(shop, do="accept", way="money", money_minor=300))
    done(shop.post("orders/1/returned", {"revision": see(shop)["revision"], "note": "A part"}))
    done(reply(shop, do="finish"))
    ended = done(go(shop, "canceled"))
    # Nothing goes back twice: neither the 2.00 nor the 3.00.
    assert ended["to_return_minor"] == total - 300
    done(shop.post("orders/1/returned", {"revision": see(shop)["revision"], "note": "The rest"}))
    assert see(shop)["real"]["payment"]["returned_minor"] == total + 200


def test_details_wait_for_the_end(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = delivered(shop, shopper, products[0])
    move(shop, 29)
    send(shopper, place, DAMAGED)
    retention, now = RetentionData(shop.db), datetime.now(UTC)
    assert shop.call(retention.forget_shoppers, now + timedelta(days=60)) == 0
    for path in ("orders/1/forget", "customers/1/forget"):
        assert code(shop.post(path)) == "order_open", path
    # It is delivered, but cannot go back a step while somebody waits for an answer.
    assert see(shop)["real"]["choices"] == []
    done(reply(shop, do="refuse", reply="Too late, Amina"))
    assert shop.call(retention.forget_shoppers, now + timedelta(days=29)) == 0
    assert shop.call(retention.forget_shoppers, now + timedelta(days=31)) == 1
    [saved] = real_orders(shop)
    assert "Amina" not in repr(saved) and "Broken" not in repr(saved)
    assert saved["requests"][0]["state"] == "refused"
    assert "The owner said no." in reads(shopper, place)


def test_slow_answers_two_windows_and_strangers(
    shop: Shop, shopper: Shopper, products: list[dict], app: Any, client: TestClient
) -> None:
    from tests.filled import new_owner

    go_real(shop)
    place = delivered(shop, shopper, products[0])
    seen = see(shop)["revision"]
    send(shopper, place, DAMAGED)
    [request] = see(shop)["real"]["requests"]
    path = f"orders/1/requests/{request['id']}"
    body = {"do": "refuse", "reply": "No, sorry", "revision": seen}
    assert code(shop.post(path, body)) == "order_changed"
    assert shop.post(f"orders/1/requests/{uuid4()}", body).status_code == 404
    other = new_owner(app, client, "stranger@example.com")
    assert other.post(f"{shop.path}/{path}", body).status_code == 404

    def waiting() -> tuple[int, int]:
        found = shop.client.get(f"{shop.path}/overview?zone=UTC").json()["attention"]["waiting"]
        return found["requests"], found["slow_requests"]

    assert waiting() == (1, 0)

    async def wait() -> None:
        ago = datetime.now(UTC) - timedelta(days=3, minutes=1)
        await shop.db["orders"].update_one({}, {"$set": {"requests.0.at": ago}})

    shop.call(wait)
    assert waiting() == (1, 1)
    done(reply(shop, do="refuse", reply="No, sorry"))
    assert waiting() == (0, 0)
    one = {"X-Forwarded-For": "41.78.0.1"}
    strange = {**DAMAGED, "reason": "x"}
    answers = [send(shopper, place, strange, headers=one).status_code for _ in range(6)]
    assert answers == [422] * 5 + [429]
