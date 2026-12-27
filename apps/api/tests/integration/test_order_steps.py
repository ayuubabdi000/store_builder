"""The owner leads real orders to their end (Story 6, FR-414 to FR-421, FR-427, FR-431)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import html
import io
import json
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from store_builder.core.database import RetentionData
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_real_orders import left, pieces
from tests.real import go_real, order_now, real_orders, send
from tests.shop import API, Shop

STEPS = ("to_pay", "to_check", "to_deliver", "on_the_way", "ready", "delivered", "canceled")


def code(answer: Any) -> str:
    return str(answer.json()["error"]["code"])


def see(shop: Shop, number: int = 1) -> Any:
    answer = shop.client.get(f"{shop.path}/orders/{number}")
    assert answer.status_code == 200, answer.text
    return answer.json()


def go(shop: Shop, to: str, number: int = 1, **more: Any) -> Any:
    body = {"to": to, "revision": see(shop, number)["revision"], **more}
    return shop.post(f"orders/{number}/step", body)


def done(answer: Any) -> Any:
    assert answer.status_code == 200, answer.text
    return answer.json()["real"]


def reads(shopper: Any, place: str) -> str:
    return html.unescape(shopper.client.get(place).text)


def put_at(shop: Shop, step: str, by: str = "owner", way: str = "area", kind: str = "mobile"):  # type: ignore[no-untyped-def]
    """Moves the first order there, without the way to it."""

    async def change() -> None:
        now = datetime.now(UTC)
        entry = {"step": step, "at": now, "by": by, "note": ""}
        before = {"step": "to_deliver", "at": now, "by": "owner", "note": ""}
        payment = {"kind": kind}
        if kind != "cash":
            payment |= {"service": "EVC Plus", "number": "061 234", "name": "Asha"}
        delivery = {"kind": way, "name": "Hodan", "price_minor": 150, "time": ""}
        state = {"delivered": "done", "canceled": "canceled"}.get(step, "new")
        fields = {
            "step": step, "steps": [before, entry], "payment": payment, "delivery": delivery,
            "state": state, "details_until": now + timedelta(days=30),
        }  # fmt: skip
        await shop.db["orders"].update_one({"is_test": False}, {"$set": fields})

    shop.call(change)


def test_a_paid_order_comes_to_its_end(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    seen = see(shop)["real"]
    assert seen["choices"] == ["to_deliver", "canceled"] and seen["paid"] is False
    assert (seen["customer_phone"], seen["delivery"]["name"]) == ("+252617654321", "Hodan")
    assert seen["customer_address"] == "Near the old market\ngreen door"
    send(shopper, place, {"do": "paid", "reference": "AB12345"})
    seen = see(shop)["real"]
    assert seen["payment"]["reference"] == "AB12345" and seen["payment"]["reported_at"]
    assert seen["payment"]["reference_changed"] is False and seen["paid"] is False
    # Somebody who lost the address of their page gets it from the owner.
    lost = shop.post("orders/1/link").json()["address"]
    assert lost.endswith(place) and "//bee." in lost
    assert shop.post("orders/9/link").status_code == 404
    # "I cannot find it"
    asked = done(go(shop, "to_pay", note="Is the last digit right?"))
    assert asked["step"] == "to_pay" and asked["pay_until"]
    page = reads(shopper, place)
    assert "could not find your payment" in page and "Is the last digit right?" in page
    send(shopper, place, {"do": "paid", "reference": "AB12346"})
    assert see(shop)["real"]["payment"]["reference_changed"] is True
    # "I received the money"
    paid = done(go(shop, "to_deliver"))
    total = see(shop)["total_minor"]
    assert paid["paid"] and paid["payment"]["arrived_minor"] == total and not paid["pay_until"]
    assert paid["missing_minor"] == paid["to_return_minor"] == 0
    page = reads(shopper, place)
    assert "The owner received your money" in page and "Payment received" in page
    assert "I have paid" not in page and "061 234 5678" not in page
    send(shopper, place, {"do": "paid", "reference": "ZZ99999"})
    assert see(shop)["real"]["payment"]["reference"] == "AB12346"
    assert done(go(shop, "on_the_way"))["choices"] == ["delivered", "to_deliver", "canceled"]
    assert "On the way to Hodan" in reads(shopper, place)
    # One step back, and forward again.
    assert done(go(shop, "to_deliver"))["step"] == "to_deliver"
    done(go(shop, "on_the_way"))
    ended = done(go(shop, "delivered"))
    assert ended["choices"] == ["on_the_way"]
    assert see(shop)["state"] == "done" and "Thank you for your order" in reads(shopper, place)
    until = datetime.fromisoformat(ended["details_until"]) - datetime.now(UTC)
    assert timedelta(days=29) < until < timedelta(days=30, minutes=1)
    back = done(go(shop, "on_the_way"))
    assert see(shop)["state"] == "new" and "ended_at" not in real_orders(shop)[0]
    assert datetime.fromisoformat(back["details_until"]) - datetime.now(UTC) > timedelta(days=170)
    done(go(shop, "delivered"))
    # Everything that happened is there, with who did it.
    story = [(one["step"], one["by"]) for one in see(shop)["real"]["steps"]]
    assert story == [
        ("to_pay", "shopper"), ("to_check", "shopper"), ("to_pay", "owner"),
        ("to_check", "shopper"), ("to_deliver", "owner"), ("on_the_way", "owner"),
        ("to_deliver", "owner"), ("on_the_way", "owner"), ("delivered", "owner"),
        ("on_the_way", "owner"), ("delivered", "owner"),
    ]  # fmt: skip
    events = shop.records("events", {"type": "order.step"})
    assert len(events) == len(story) and "AB12346" not in repr(events)


def test_only_the_steps_of_the_table(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    order_now(shop, shopper, products[0])
    allowed = {
        ("to_pay", "area"): {"to_deliver", "canceled"},
        ("to_check", "area"): {"to_deliver", "to_pay", "canceled"},
        ("to_deliver", "area"): {"on_the_way", "delivered", "canceled"},
        ("to_deliver", "collect"): {"ready", "delivered", "canceled"},
        ("on_the_way", "area"): {"delivered", "to_deliver", "canceled"},
        ("ready", "collect"): {"delivered", "to_deliver", "canceled"},
        ("delivered", "area"): {"to_deliver"},  # the step before
        ("canceled", "area"): set(),
    }
    for (step, way), possible in allowed.items():
        for to in STEPS:
            put_at(shop, step, way=way)
            answer = go(shop, to)
            assert (answer.status_code == 200) is (to in possible), (step, way, to, answer.text)
            if to not in possible:
                assert code(answer) == "step_not_allowed"
    # Only one that ended by itself can be taken up again.
    put_at(shop, "canceled", by="time")
    assert done(go(shop, "to_deliver"))["paid"] is True
    # Money is never confirmed anywhere else.
    put_at(shop, "to_deliver")
    for more in ({"paid": True}, {"arrived_minor": 500}):
        assert code(go(shop, "delivered", **more)) == "step_not_allowed"
    for wrong in ({"arrived_minor": 0}, {"note": "x" * 201}, {"card": "1"}):
        assert go(shop, "canceled", **wrong).status_code == 422
    assert shop.post("orders/99/step", {"to": "canceled", "revision": 1}).status_code == 404


def test_cash_counts_only_after_a_yes(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0], pay="cash", way="collect")
    assert see(shop)["real"]["choices"] == ["ready", "delivered", "canceled"]
    done(go(shop, "ready"))
    assert "Bakara market" in reads(shopper, place)
    asked = go(shop, "delivered")
    assert asked.status_code == 422 and "paid" in asked.json()["error"]["fields"]
    assert done(go(shop, "delivered", paid=False))["paid"] is False
    assert "Payment received" not in reads(shopper, place)
    overview = f"{shop.path}/overview?zone=UTC"
    assert shop.client.get(overview).json()["sales"]["now"] == 0
    # The money came later: one step back, and again with a yes.
    done(go(shop, "ready"))
    paid = done(go(shop, "delivered", paid=True))
    assert paid["paid"] and paid["payment"]["arrived_minor"] == see(shop)["total_minor"]
    assert "Payment received" in reads(shopper, place)
    assert shop.client.get(overview).json()["sales"]["now"] == see(shop)["total_minor"]


def test_too_little_and_too_much(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    total = see(shop)["total_minor"]
    short = done(go(shop, "to_deliver", arrived_minor=total - 100))
    assert short["missing_minor"] == 100 and short["to_return_minor"] == 0
    assert "$1 is still missing" in reads(shopper, place)

    second = order_now(shop, shopper, products[0])
    much = done(go(shop, "to_deliver", 2, arrived_minor=total + 250))
    assert much["to_return_minor"] == 250 and much["missing_minor"] == 0
    assert "sends $2.50 back" in reads(shopper, second)
    counted = shop.client.get(f"{shop.path}/orders?step=to_return").json()
    assert [one["number"] for one in counted["orders"]] == [2]
    assert counted["waiting"]["to_return"] == 1
    seen = see(shop, 2)["revision"]
    body = {"revision": seen, "note": "By EVC Plus, today"}
    assert shop.post("orders/2/returned", {**body, "note": " "}).status_code == 422
    assert code(shop.post("orders/2/returned", {**body, "revision": 1})) == "order_changed"
    back = done(shop.post("orders/2/returned", body))
    assert back["to_return_minor"] == 0 and back["payment"]["returned_minor"] == 250
    assert "By EVC Plus, today" in reads(shopper, second)
    assert code(shop.post("orders/2/returned", {**body, "revision": seen + 1})) == (
        "nothing_to_return"
    )
    # Canceled afterwards: all that is still here goes back, and not the 2.50 again.
    canceled = done(go(shop, "canceled", 2, note="Sold out"))
    assert canceled["to_return_minor"] == total
    page = reads(shopper, second)
    assert "This order is canceled" in page and "Sold out" in page


def test_a_canceled_order_returns_pieces_and_money(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    pieces(shop, products[0], 5)
    order_now(shop, shopper, products[0], 2)
    order_now(shop, shopper, products[0], 2)
    assert left(shop) == 1
    # Not paid, so no money goes back.
    unpaid = done(go(shop, "canceled", 1))
    assert unpaid["to_return_minor"] == 0 and left(shop) == 3
    done(go(shop, "to_deliver", 2))
    paid = done(go(shop, "canceled", 2))
    assert paid["to_return_minor"] == see(shop, 2)["total_minor"] and left(shop) == 5
    assert go(shop, "canceled", 2).status_code == 409 and left(shop) == 5
    steps = shop.client.get(f"{shop.path}/steps").json()["steps"]
    waiting = next(one for one in steps if one["id"] == "orders") if steps else None
    assert waiting is not None

    # Ended by itself, and the money came late: only with enough pieces.
    async def end() -> None:
        entry = {"step": "canceled", "at": datetime.now(UTC), "by": "time", "note": ""}
        # Such an order was never paid.
        never = {"payment.confirmed_at": "", "payment.arrived_minor": "",
                 "payment.to_return_minor": ""}  # fmt: skip
        change = {"$push": {"steps": entry}, "$unset": never}
        await shop.db["orders"].update_one({"number": 1}, change)

    shop.call(end)
    assert done(go(shop, "to_deliver", 1))["paid"] and left(shop) == 3
    order_now(shop, shopper, products[0], 3)
    done(go(shop, "canceled", 1))
    shop.call(end)
    order_now(shop, shopper, products[0], 1)
    order_now(shop, shopper, products[0], 1)
    refused = go(shop, "to_deliver", 1)
    assert code(refused) == "not_available" and left(shop) == 0


def test_two_windows(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    seen = see(shop)["revision"]
    send(shopper, place, {"do": "paid", "reference": "AB12345"})
    # What the owner sees is older than the payment number.
    late = shop.post("orders/1/step", {"to": "canceled", "revision": seen})
    assert late.status_code == 409 and code(late) == "order_changed"
    assert see(shop)["real"]["step"] == "to_check"
    assert code(shop.post("orders/1/state", {"state": "done", "revision": seen + 1})) == "use_steps"


def test_one_payment_number_for_two_orders(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    for _ in range(2):
        place = order_now(shop, shopper, products[0])
        send(shopper, place, {"do": "paid", "reference": "ab 12345"})
    assert see(shop, 1)["same_reference"] == [2] and see(shop, 2)["same_reference"] == [1]

    def found(text: str) -> list[int]:
        answer = shop.post("orders/search", {"text": text})
        assert answer.status_code == 200, answer.text
        return [one["number"] for one in answer.json()["orders"]]

    assert found("AB12345") == found("061 7654321") == found("amina") == [2, 1]
    assert found("2") == [2] and found("7654321") == [2, 1] and found("nobody") == []


def test_lists_name_what_waits(
    shop: Shop, client: TestClient, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    assert shop.client.get(f"{shop.path}/orders").json()["waiting"] is None
    places = [order_now(shop, shopper, products[0]) for _ in range(4)]
    send(shopper, places[1], {"do": "paid", "reference": "AB12345"})
    done(go(shop, "to_deliver", 3))
    done(go(shop, "to_deliver", 4))
    done(go(shop, "on_the_way", 4))

    def listed(step: str) -> list[int]:
        found = shop.client.get(f"{shop.path}/orders?step={step}").json()
        return [one["number"] for one in found["orders"]]

    assert [listed(one) for one in ("to_pay", "to_check", "to_deliver", "under_way")] == [
        [1], [2], [3], [4],
    ]  # fmt: skip
    assert shop.client.get(f"{shop.path}/orders?step=other").status_code == 422
    # The same person, by the phone number. Unpaid money is not counted.
    [person] = shop.client.get(f"{shop.path}/customers").json()["customers"]
    total = see(shop)["total_minor"]
    assert (person["phone"], person["email"]) == ("+252617654321", None)
    assert (person["orders"], person["total_minor"], person["is_test"]) == (4, 2 * total, False)
    one = shop.client.get(f"{shop.path}/customers/2").json()
    assert [each["number"] for each in one["orders"]] == [4, 3, 2, 1]


def test_the_details_go_when_they_should(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0], email="amina@example.com")
    send(shopper, place, {"do": "paid", "reference": "AB12345"})
    done(go(shop, "to_deliver", note="Thank you, Amina Yusuf"))
    for path in ("orders/1/forget", "customers/1/forget"):
        assert code(shop.post(path)) == "order_open", path

    download = {"password": "a long test password"}
    file = zipfile.ZipFile(
        io.BytesIO(shop.client.post(f"{API}/account/download", json=download).content)
    )
    data = json.loads(file.read("data.json"))["stores"][0]["orders"][0]
    assert data["customer_phone"] == "+252617654321" and data["payment_number"] == "AB12345"
    assert data["delivery"]["name"] == "Hodan" and len(data["steps"]) == 3
    [folder] = {name.split("/")[0] for name in file.namelist() if name.endswith("orders.csv")}
    table = file.read(f"{folder}/orders.csv").decode("utf-8-sig")
    assert "green door" in table and "AB12345" in table

    done(go(shop, "canceled"))
    revision = see(shop)["revision"]
    body = {"revision": revision, "note": "To 061 7654321"}
    done(shop.post("orders/1/returned", body))
    gone = ("Amina", "Yusuf", "7654321", "green door", "amina@", "AB12345")
    before = repr(real_orders(shop))
    assert all(word in before for word in gone)
    # By itself, 30 days after the end, and not before.
    retention, now = RetentionData(shop.db), datetime.now(UTC)
    assert shop.call(retention.forget_shoppers, now + timedelta(days=29)) == 0
    assert shop.call(retention.forget_shoppers, now + timedelta(days=31)) == 1
    [saved] = real_orders(shop)
    assert not [word for word in gone if word in repr(saved)]
    # What the owner needs for the books is still there, and the pages still work.
    assert saved["payment"]["arrived_minor"] == saved["total_minor"]
    seen = see(shop)["real"]
    assert seen["customer_phone"] is None and seen["payment"]["reference"] is None
    assert "This order is canceled" in reads(shopper, place)
    # Tests get no new fields.
    assert shop.post("orders/1/forget").status_code == 204


def test_forgetting_on_request(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    order_now(shop, shopper, products[0])
    order_now(shop, shopper, products[0])
    done(go(shop, "canceled", 1))
    # Another order of this person is still open.
    assert code(shop.post("customers/1/forget")) == "order_open"
    done(go(shop, "canceled", 2))
    assert shop.post("customers/1/forget").json() == {"orders": 2}
    assert "Amina" not in repr(real_orders(shop)) and "green door" not in repr(real_orders(shop))
    assert shop.client.get(f"{shop.path}/customers").json()["total"] == 0
    # Without the details, an ended order cannot be taken up again.
    assert go(shop, "to_deliver", 1).status_code == 409


def test_nobody_else(
    shop: Shop, shopper: Shopper, products: list[dict], app: Any, client: TestClient
) -> None:
    from tests.filled import new_owner

    go_real(shop)
    order_now(shop, shopper, products[0])
    other = new_owner(app, client, "stranger@example.com")
    path = f"{shop.path}/orders/1"
    for name, body in (("step", {"to": "canceled", "revision": 1}),
                       ("returned", {"revision": 1, "note": "mine"}), ("link", None)):  # fmt: skip
        assert other.post(f"{path}/{name}", body).status_code == 404
    assert see(shop)["real"]["step"] == "to_pay"
