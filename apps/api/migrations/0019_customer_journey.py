"""Real orders, ways to sell, and several pictures (specs/005-customer-journey/data-model.md).

It only adds to the rules that are there. Every older record stays valid.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
MAYBE_ID = {"bsonType": ["binData", "null"]}
DATE = {"bsonType": "date"}
BOOL = {"bsonType": "bool"}
MONEY = {"bsonType": ["int", "long"], "minimum": 0}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _maybe(rule: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [rule, {"bsonType": "null"}]}


def _number(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "int", "minimum": least, "maximum": most}


def _list(least: int, most: int, item: dict[str, Any]) -> dict[str, Any]:
    return {"bsonType": "array", "minItems": least, "maxItems": most, "items": item}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


KIND = {"enum": ["mobile", "bank", "cash"]}
# Whom a shopper pays. There is no field for a card, a PIN, or a code, and there must never be one.
RECEIVER = {"service": _text(1, 60), "number": _text(4, 40), "name": _text(2, 80)}
STEP = {
    "enum": ["to_pay", "to_check", "to_deliver", "on_the_way", "ready", "delivered", "canceled"]
}
SELLING = _exactly(
    {
        "_id": ID,
        "store_id": ID,
        "methods": _list(
            0, 10, _exactly({"id": ID, "kind": KIND, "on": BOOL}, **RECEIVER, highest_minor=MONEY)
        ),
        "areas": _list(
            0,
            20,
            _exactly({"id": ID, "name": _text(1, 60), "price_minor": MONEY, "time": _text(0, 60)}),
        ),
        "collect": _exactly({"on": BOOL, "place": _text(0, 200), "time": _text(0, 60)}),
        "returns": _text(0, 2000),
        "return_days": _number(0, 60),
        "pay_hours": _number(6, 168),
        "revision": {"bsonType": "int", "minimum": 1},
        "updated_at": DATE,
    }
)
REAL = _exactly(
    {"state": {"enum": ["asked", "given", "refused", "stopped"]}},
    reason=_text(1, 500),
    asked_at=DATE,
    decided_at=DATE,
)
REQUEST = _exactly(
    {
        "id": ID,
        "at": DATE,
        "reason": {"enum": ["not_arrived", "damaged", "wrong", "not_wanted"]},
        "items": _list(
            1, 100, _exactly({"product_id": ID, "variant_id": MAYBE_ID, "quantity": _number(1, 20)})
        ),
        "text": _text(0, 500),
        "state": {"enum": ["asked", "accepted", "refused", "finished"]},
    },
    way={"enum": ["money", "replace"]},
    reply=_text(0, 500),
    money_minor=MONEY,
    back_to_stock=BOOL,
    answered_at=DATE,
    finished_at=DATE,
)
ORDER = {
    "is_test": BOOL,
    "step": STEP,
    "steps": _list(
        1,
        50,
        _exactly(
            {
                "step": STEP,
                "at": DATE,
                "by": {"enum": ["shopper", "owner", "time"]},
                "note": _text(0, 200),
            }
        ),
    ),
    "customer_phone": _maybe({"bsonType": "string", "pattern": "^[+][1-9][0-9]{6,14}$"}),
    "customer_address": _maybe(_text(0, 300)),
    "language": {"enum": ["en", "so"]},
    "delivery": _exactly(
        {
            "kind": {"enum": ["area", "collect"]},
            "name": _text(0, 200),
            "price_minor": MONEY,
            "time": _text(0, 60),
        }
    ),
    "payment": _exactly(
        {"kind": KIND},
        **RECEIVER,
        reference=_maybe(_text(4, 40)),
        reported_at=DATE,
        arrived_minor=MONEY,
        confirmed_at=DATE,
        to_return_minor=MONEY,
        returned_at=DATE,
        returned_note=_text(0, 200),
    ),
    "goods_minor": MONEY,
    "pay_until": DATE,
    "ended_at": DATE,
    "requests": _list(0, 5, REQUEST),
    "answer": _exactly({"good": BOOL, "text": _text(0, 500), "at": DATE}),
}
# An order is a test, or it has everything that a real one needs.
TEST_OR_COMPLETE = [
    {"properties": {"is_test": {"enum": [True]}}},
    {"required": ["step", "steps", "delivery", "payment", "goods_minor"]},
]
PICTURES = _list(0, 4, _exactly({"ref": _text(1, 100), "alt": _text(1, 200)}))


async def _add(database: Database, name: str, fields: dict[str, Any], **rules: Any) -> None:
    validator = (await database[name].options())["validator"]
    validator["$jsonSchema"]["properties"].update(fields)
    validator["$jsonSchema"].update(rules)
    await database.command("collMod", name, validator=validator)


async def up(database: Database) -> None:
    await _add(database, "orders", ORDER, anyOf=TEST_OR_COMPLETE)
    await _add(
        database,
        "stores",
        {"real": _maybe(REAL), "language": {"enum": ["en", "so"]}, "listed": BOOL},
    )
    await _add(database, "products", {"pictures": PICTURES})
    selling = {"$jsonSchema": SELLING}
    if "selling" in await database.list_collection_names():
        await database.command("collMod", "selling", validator=selling)
    else:
        await database.create_collection("selling", validator=selling)
    await database["selling"].create_index("store_id", unique=True)
    orders, there = database["orders"], {"$exists": True}
    await orders.create_index(
        [("store_id", 1), ("step", 1), ("number", 1)], partialFilterExpression={"step": there}
    )
    await orders.create_index("pay_until", partialFilterExpression={"pay_until": there})
    await orders.create_index(
        [("store_id", 1), ("payment.reference", 1)],
        partialFilterExpression={"payment.reference": {"$type": "string"}},
    )
    await database["stores"].create_index(
        "real.state", partialFilterExpression={"real.state": there}
    )
