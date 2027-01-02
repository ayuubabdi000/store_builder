"""The records of the customer journey: what the database accepts, and that old ones stay valid."""

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from pymongo.errors import DuplicateKeyError, WriteError

from migrations.run import migrate
from store_builder.core.database import Database
from tests.security.test_store_isolation import EXAMPLES, NOW

LATER = NOW + timedelta(days=2)
ORDER = EXAMPLES["orders"]
LINE = {"product_id": uuid4(), "variant_id": None, "quantity": 1}
REAL: dict[str, Any] = {
    **ORDER,
    "is_test": False,
    "state": "new",
    "revision": 1,
    "step": "to_pay",
    "steps": [{"step": "to_pay", "at": NOW, "by": "shopper", "note": ""}],
    "customer_email": None,
    "customer_phone": "+252612345678",
    "customer_address": "Near the old market",
    "language": "so",
    "delivery": {"kind": "area", "name": "Hodan", "price_minor": 150, "time": "1 day"},
    "payment": {"kind": "mobile", "service": "EVC Plus", "number": "0612345678", "name": "Asha"},
    "goods_minor": 200,
    "total_minor": 350,
    "pay_until": LATER,
}
HELP = {
    "id": uuid4(),
    "at": NOW,
    "reason": "damaged",
    "items": [LINE],
    "text": "It is broken.",
    "state": "asked",
}


def record(**changes: Any) -> dict[str, Any]:
    return {"_id": uuid4(), "store_id": uuid4(), **REAL, "cart_id": uuid4(), **changes}


async def test_old_and_real_orders_are_accepted(app_db: Database) -> None:
    old = {"_id": uuid4(), "store_id": uuid4(), **ORDER, "cart_id": uuid4()}
    await app_db["orders"].insert_one(old)
    paid = {**REAL["payment"], "reference": "TX 12-34", "reported_at": NOW}
    for good in (
        record(),
        record(step="to_check", payment=paid),
        record(payment={"kind": "cash"}, step="to_deliver"),
        record(delivery={"kind": "collect", "name": "Shop", "price_minor": 0, "time": ""}),
        record(state="done", step="delivered", ended_at=NOW, requests=[HELP]),
        record(state="done", step="delivered", answer={"good": True, "text": "", "at": NOW}),
        # Without its shopper, once the time is over.
        record(customer_name=None, customer_phone=None, customer_address=None, details_until=None),
    ):
        await app_db["orders"].insert_one(good)


@pytest.mark.parametrize(
    "changes",
    [
        {"step": "paid"},
        {"steps": []},
        {"customer_phone": "0612345678"},
        {"delivery": {**REAL["delivery"], "price_minor": -1}},
        {"payment": {**REAL["payment"], "pin": "1234"}},
        {"payment": {**REAL["payment"], "card_number": "4111"}},
        {"language": "fr"},
        {"requests": [HELP] * 6},
        {"requests": [{**HELP, "reason": "bored"}]},
        {"answer": {"good": True, "text": "x" * 501, "at": NOW}},
    ],
)
async def test_wrong_orders_are_refused(app_db: Database, changes: dict[str, Any]) -> None:
    with pytest.raises(WriteError):
        await app_db["orders"].insert_one(record(**changes))


@pytest.mark.parametrize("missing", ["step", "steps", "delivery", "payment", "goods_minor"])
async def test_a_real_order_is_complete(app_db: Database, missing: str) -> None:
    one = record()
    del one[missing]
    with pytest.raises(WriteError):
        await app_db["orders"].insert_one(one)


async def test_ways_to_sell(app_db: Database) -> None:
    store_id, example = uuid4(), EXAMPLES["selling"]
    await app_db["selling"].insert_one({"_id": uuid4(), "store_id": store_id, **example})
    with pytest.raises(DuplicateKeyError):  # one for each store
        await app_db["selling"].insert_one({"_id": uuid4(), "store_id": store_id, **example})
    area = example["areas"][0]
    for wrong in (
        {"areas": [{**area, "id": uuid4()} for _ in range(21)]},
        {"areas": [{**area, "price_minor": -5}]},
        {"methods": [{**example["methods"][0], "kind": "card"}]},
        {"pay_hours": 5},
        {"return_days": 61},
        {"returns": "x" * 2001},
    ):
        with pytest.raises(WriteError):
            one = {"_id": uuid4(), "store_id": uuid4(), **example, **wrong}
            await app_db["selling"].insert_one(one)


async def test_permission_and_pictures(app_db: Database) -> None:
    store = {
        "_id": uuid4(),
        "workspace_id": uuid4(),
        "public_id": uuid4().hex,
        "status": "live",
        "public_access": True,
        "created_at": NOW,
    }
    await app_db["stores"].insert_one({**store, "real": {"state": "asked", "asked_at": NOW}})
    product = {"_id": uuid4(), "store_id": uuid4(), **EXAMPLES["products"]}
    picture = {"ref": str(uuid4()), "alt": "From the side"}
    await app_db["products"].insert_one({**product, "pictures": [picture] * 4})
    with pytest.raises(WriteError):
        await app_db["products"].update_one(
            {"_id": product["_id"]}, {"$set": {"pictures": [picture] * 1_001}}
        )
    with pytest.raises(WriteError):
        await app_db["stores"].update_one(
            {"_id": store["_id"]}, {"$set": {"real": {"state": "maybe"}}}
        )


async def test_it_can_be_repeated(admin_db: Database, app_db: Database) -> None:
    """A stop before the last line of a migration runs it again, and then all later ones."""
    await admin_db["migrations"].delete_many({"_id": {"$gte": "0019"}})
    assert (await migrate(admin_db))[:2] == ["0019_customer_journey", "0020_following_orders"]
    await app_db["orders"].insert_one(record(return_days=14))
    await app_db["orders"].insert_one(record())
