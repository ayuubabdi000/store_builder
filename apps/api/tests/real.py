"""A store that takes real orders, and a shopper who orders there. All names are invented."""

import re
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from tests.integration.test_information import make_real
from tests.security.test_store_isolation import EXAMPLES
from tests.shop import Shop

CONTACT = {"name": "Asha Ali", "email": "a@example.com", "phone": "+252612345678", "whatsapp": True}
ME = {
    "name": "Amina Yusuf",
    "phone": "+252 61 7654321",
    "address": "Near the old market\ngreen door",
    "email": "",
}


def show_version(shop: Shop, *, real: bool) -> None:
    """The version that shoppers see. Only what it says about orders counts here."""

    async def change() -> None:
        store = await shop.db["stores"].find_one({})
        assert store
        config, version = uuid4(), uuid4()
        fields: dict[str, dict[str, Any]] = {
            "store_configs": {"_id": config, "settings": {"real": real}, "revision": 900},
            "store_versions": {"_id": version, "config_id": config, "number": 900},
            "deployments": {"_id": uuid4(), "version_id": version, "status": "live"},
        }
        for name, given in fields.items():
            await shop.db[name].delete_many({"store_id": store["_id"]})
            record = {**EXAMPLES[name], **given, "store_id": store["_id"]}
            if name == "deployments":
                record["finished_at"] = datetime.now(UTC)
            await shop.db[name].insert_one(record)
            if name == "deployments":
                open_now = {"public_access": True, "status": "live"}
                shown = {"$set": {"shown_deployment_id": record["_id"], **open_now}}
                await shop.db["stores"].update_one({"_id": store["_id"]}, shown)

    shop.call(change)


def go_real(shop: Shop, **changes: Any) -> None:
    """Prepared, allowed by the operator, and published again."""
    assert shop.client.put(f"{shop.path}/contact", json=CONTACT).status_code == 200
    make_real(shop, **changes)
    show_version(shop, real=True)


def selling(shop: Shop) -> Any:
    return shop.client.get(f"{shop.path}/selling").json()


def details(shop: Shop, pay: str = "mobile", way: str = "Hodan", **changes: Any) -> dict[str, str]:
    """What a shopper types."""
    now = selling(shop)
    ways = {**{one["name"]: one["id"] for one in now["areas"]}, "collect": "collect"}
    pays = {one["kind"]: one["id"] for one in now["methods"] if one["on"]}
    return {**ME, "way": ways[way], "pay": pays[pay], **changes}


def send(shopper: Any, path: str, given: dict[str, str], **more: Any) -> Any:
    headers = {**shopper.headers, **more.pop("headers", {})}
    return shopper.client.post(path, data=given, headers=headers, follow_redirects=False, **more)


def agreed(page: str) -> str:
    found = re.search(r'name="agreed" value="([0-9a-f]{64})"', page)
    assert found, page
    return found[1]


def order_now(shop: Shop, shopper: Any, product: dict, quantity: int = 1, **changes: Any) -> str:
    """The whole way. Returns the private address."""
    assert shopper.put(product, quantity).status_code == 200
    given = details(shop, **changes)
    checked = send(shopper, "/-/order", {**given, "do": "check"})
    assert checked.status_code == 200, checked.text
    done = send(shopper, "/-/order", {**given, "agreed": agreed(checked.text), "do": "order"})
    assert done.status_code == 303, done.text
    place: str = done.headers["location"]
    assert re.fullmatch(r"/-/order/[\w-]{43}", place), place
    return place


def real_orders(shop: Shop) -> list[dict]:
    return sorted(shop.records("orders", {"is_test": False}), key=lambda one: one["number"])
