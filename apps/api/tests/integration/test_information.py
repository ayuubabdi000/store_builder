"""What shoppers can read before they buy, in a store with real orders (FR-439, FR-443)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import json
from typing import Any

from fastapi.testclient import TestClient

from store_builder.core.database import StoreData
from store_builder.sandbox.proxy import read_catalog
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_selling import CASH, MOBILE, WAYS
from tests.shop import Shop


def make_real(shop: Shop, **changes: Any) -> None:
    seen = shop.client.get(f"{shop.path}/selling").json()["revision"]
    saved = shop.client.put(f"{shop.path}/selling", json={**WAYS, **changes, "revision": seen})
    assert saved.status_code == 200, saved.text
    body = {
        "methods": [MOBILE, CASH, {**MOBILE, "service": "Hidden bank", "on": False}],
        "password": "a long test password",
        "revision": seen + 1,
    }
    assert shop.client.put(f"{shop.path}/selling/methods", json=body).status_code == 200

    async def give() -> None:
        change = {"$set": {"real": {"state": "given"}}}
        await shop.db["stores"].update_one({}, change)

    shop.call(give)


def summary(shop: Shop, client: TestClient) -> Any:
    [record] = shop.records("stores")
    return client.get(f"/storefront/v1/stores/{record['public_id']}/selling")


def test_a_test_store_says_nothing(
    shop: Shop, client: TestClient, shopper: Shopper, products: list[dict]
) -> None:
    assert shopper.client.get("/-/info").status_code == 404
    assert summary(shop, client).status_code == 404
    shopper.put(products[0])
    cart = shopper.get()
    assert cart["delivery_from_minor"] is None and cart["collect"] is False


def test_what_a_shopper_reads(
    shop: Shop, client: TestClient, shopper: Shopper, products: list[dict]
) -> None:
    make_real(shop, returns="Bring it <b>back</b>.\nWith the bill.")
    answer = shopper.client.get("/-/info?product=honey-candle")
    text = answer.text
    assert answer.status_code == 200 and answer.headers["cache-control"] == "no-store"
    for words in ("Hodan, 1 day", "$1.50", "Karaan", "Free", "Bakara market, 9 to 17", "EVC Plus",
                  "Cash on delivery", "up to $50", "within 14 days", "directly, and not Upstoro",
                  "Never send anybody your PIN", "/-/ask?product=honey-candle"):  # fmt: skip
        assert words in text, words
    # Nobody pays before ordering, so no number is shown here. What is off is not there at all.
    assert "061" not in text and "Asha" not in text and "Hidden bank" not in text
    assert "&lt;b&gt;back&lt;/b&gt;" in text and "<script" not in text
    assert "default-src 'none'" in answer.headers["content-security-policy"]
    found = summary(shop, client).json()
    assert found == {
        "delivery_from_minor": 0,
        "delivery_to_minor": 150,  # so nobody reads "free" and then pays
        "areas": 2,
        "collect": True,
        "ways_to_pay": ["EVC Plus", "cash"],
        "return_days": 14,
        "currency": found["currency"],
    }
    shopper.put(products[0])
    cart = shopper.get()
    assert (cart["delivery_from_minor"], cart["delivery_to_minor"]) == (0, 150)
    assert cart["collect"] is True


def test_a_store_in_its_sandbox_reads_the_same(shop: Shop, products: list[dict]) -> None:
    [record] = shop.records("stores")
    path = f"/storefront/v1/stores/{record['public_id']}/selling"

    def ask(address: str) -> tuple[int, dict]:
        async def read() -> Any:
            store = StoreData(shop.db, record["_id"])
            return await read_catalog(store, record["public_id"], "GET", address)

        status, _, body = shop.call(read)
        return status, json.loads(body)

    assert ask(path) == (404, {})
    make_real(shop, areas=[], return_days=0)
    status, found = ask(path)
    assert status == 200 and found["delivery_from_minor"] is None and found["collect"] is True
    assert "number" not in json.dumps(found)
    assert ask(path + "/methods")[0] == ask("/storefront/v1/stores/other/selling")[0] == 404
