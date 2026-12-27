"""Unpaid orders end by themselves (Story 7, FR-419, FR-420)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from store_builder.commerce import ending
from store_builder.commerce.ending import end_due
from store_builder.commerce.order_steps import end_unpaid
from store_builder.core.database import RetentionData, StoreData
from tests.integration.test_order_steps import code, done, go, reads, see
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_real_orders import left, pieces
from tests.real import go_real, order_now, real_orders, send
from tests.shop import Shop


def end(shop: Shop, hours: float) -> int:
    return int(
        shop.call(end_due, RetentionData(shop.db), datetime.now(UTC) + timedelta(hours=hours))
    )


def test_the_last_piece_is_free_again(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    pieces(shop, products[0], 1)
    place = order_now(shop, shopper, products[0])
    assert left(shop) == 0 and shopper.put(products[0]).status_code == 409
    assert end(shop, 47.9) == 0 and see(shop)["real"]["step"] == "to_pay"
    assert end(shop, 48.1) == 1 and end(shop, 48.1) == 0
    [order] = real_orders(shop)
    assert order["step"] == order["state"] == "canceled" and order["steps"][-1]["by"] == "time"
    assert "pay_until" not in order and left(shop) == 1
    page = reads(shopper, place)
    assert "ended, because it was not paid in time" in page and "061 234 5678" not in page
    order_now(shop, shopper, products[0])
    assert left(shop) == 0
    # Its money comes late, but the piece is sold. So the owner sends it back, and notes it.
    assert code(go(shop, "to_deliver", 1)) == "not_available"
    seen = see(shop, 1)
    body = {"revision": seen["revision"], "note": "By EVC Plus"}
    assert code(shop.post("orders/1/returned", body)) == "nothing_to_return"
    real = done(shop.post("orders/1/returned", {**body, "arrived_minor": 900}))
    assert real["payment"]["returned_minor"] == 900 and real["to_return_minor"] == 0
    assert real["choices"] == [] and "The owner sent $9 back" in reads(shopper, place)
    again = {**body, "revision": seen["revision"] + 1, "arrived_minor": 900}
    assert shop.post("orders/1/returned", again).status_code == 409
    sales = shop.client.get(f"{shop.path}/overview?zone=UTC").json()["sales"]["now"]
    assert sales == 0  # money that went back is no sale


def test_late_money_takes_it_up_again(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    pieces(shop, products[0], 3)
    order_now(shop, shopper, products[0], 2)
    end(shop, 49)
    assert left(shop) == 3 and see(shop)["real"]["choices"] == ["to_deliver"]
    real = done(go(shop, "to_deliver"))
    assert real["paid"] and left(shop) == 1
    assert end(shop, 500) == 0  # it is paid, so no time runs any more


def test_a_reported_payment_never_ends(shop: Shop, shopper: Shopper, products: list[dict]) -> None:
    go_real(shop)
    place = order_now(shop, shopper, products[0])
    order_now(shop, shopper, products[0], pay="cash")
    send(shopper, place, {"do": "paid", "reference": "AB12345"})
    assert end(shop, 24 * 30) == 0

    # The owner is reminded instead, once the shopper has waited as long as they had for paying.
    def late() -> int:
        found = shop.client.get(f"{shop.path}/overview?zone=UTC").json()
        return int(found["attention"]["waiting"]["late"])

    assert late() == 0

    async def wait() -> None:
        ago = datetime.now(UTC) - timedelta(hours=49)
        change = {"$set": {"payment.reported_at": ago}}
        await shop.db["orders"].update_one({"number": 1}, change)

    shop.call(wait)
    assert late() == 1
    # Not found: the shopper gets the whole time again.
    done(go(shop, "to_pay"))
    assert late() == 0 and end(shop, 47) == 0 and end(shop, 49) == 1


def test_a_payment_number_in_the_same_moment(
    shop: Shop, shopper: Shopper, products: list[dict]
) -> None:
    go_real(shop)
    pieces(shop, products[0], 5)
    later = datetime.now(UTC) + timedelta(hours=49)
    for number in range(1, 5):
        place = order_now(shop, shopper, products[0])
        [store_id] = {one["store_id"] for one in real_orders(shop)}
        order_id = real_orders(shop)[-1]["_id"]
        data = StoreData(shop.db, store_id)
        with ThreadPoolExecutor(2) as both:
            ends = both.submit(shop.call, end_unpaid, data, order_id, later)
            paid = both.submit(send, shopper, place, {"do": "paid", "reference": "AB12345"})
            ended, answered = ends.result(), paid.result().status_code
        order = real_orders(shop)[-1]
        # One of them wins completely. The number is never lost while the order goes on.
        assert answered == 303 and order["number"] == number
        if ended:
            assert order["step"] == "canceled" and "reference" not in order["payment"]
        else:
            assert order["step"] == "to_check" and order["payment"]["reference"] == "AB12345"
        gone = sum(one["step"] != "canceled" for one in real_orders(shop))
        assert left(shop) == 5 - gone


def test_a_stop_in_the_middle(
    shop: Shop, shopper: Shopper, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    go_real(shop)
    pieces(shop, products[0], 5)
    for _ in range(3):
        order_now(shop, shopper, products[0])
    working, calls = ending.end_unpaid, []

    async def breaks_once(*given: Any) -> bool:
        calls.append(given)
        if len(calls) == 2:
            raise RuntimeError("stopped")
        return await working(*given)

    monkeypatch.setattr(ending, "end_unpaid", breaks_once)
    assert end(shop, 49) == 2 and left(shop) == 4  # the others did not have to wait
    assert end(shop, 49) == 1 and left(shop) == 5
