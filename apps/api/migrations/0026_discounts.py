"""Lowered prices, and codes for discounts (006, FR-509 to FR-511). Older records stay valid."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
MAYBE_ID = {"bsonType": ["binData", "null"]}
DATE = {"bsonType": "date"}
MONEY = {"bsonType": ["int", "long"], "minimum": 0, "maximum": 1_000_000_000_000}
WHOLE = {"bsonType": ["int", "long"], "minimum": 0}
KIND = {"enum": ["percent", "sum"]}
WORD = {"bsonType": "string", "pattern": "^[A-Z0-9]{3,20}$"}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


def _list(most: int, items: dict[str, Any]) -> dict[str, Any]:
    return {"bsonType": "array", "maxItems": most, "items": items}


LOWERED = _exactly({"kind": KIND, "value": MONEY, "begins": DATE, "ends": DATE})
# What was asked before, and until when. A product without versions has one price without an ID.
EARLIER = _exactly(
    {
        "until": DATE,
        "prices": _list(100, _exactly({"variant_id": MAYBE_ID, "price_minor": MONEY})),
    }
)
NEW = {
    "codes": _exactly(
        {
            "_id": ID,
            "store_id": ID,
            "word": WORD,
            "kind": KIND,
            "value": MONEY,
            "begins": DATE,
            "ends": DATE,
            "smallest_minor": MONEY,
            "most_uses": {"bsonType": ["int", "null"], "minimum": 1},
            "once_each": {"bsonType": "bool"},
            "on": {"bsonType": "bool"},
            "used": WHOLE,
            "revision": {"bsonType": "int", "minimum": 1},
            "created_at": DATE,
        }
    ),
    # Which order used a code. The phone number itself is never kept here.
    "code_uses": _exactly(
        {"_id": ID, "store_id": ID, "code_id": ID, "order_id": ID, "until": DATE}, phone=ID
    ),
}


async def _change(database: Database, name: str, fields: dict[str, Any], line: Any = None) -> None:
    validator = (await database[name].options())["validator"]
    properties = validator["$jsonSchema"]["properties"]
    properties.update(fields)
    if line:
        properties["items"]["items"]["properties"].update(line)
    await database.command("collMod", name, validator=validator)


async def up(database: Database) -> None:
    await _change(database, "products", {"lowered": LOWERED, "prices": _list(50, EARLIER)})
    await _change(database, "carts", {"code": WORD})
    await _change(
        database,
        "orders",
        {"discount": _exactly({"word": WORD, "code_id": ID, "minor": MONEY})},
        {"usual_minor": MONEY, "discount_minor": MONEY},
    )
    there = await database.list_collection_names()
    for name, schema in NEW.items():
        validator = {"$jsonSchema": schema}
        if name in there:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    await database["codes"].create_index([("store_id", 1), ("word", 1)], unique=True)
    uses = database["code_uses"]
    await uses.create_index([("store_id", 1), ("order_id", 1)], unique=True)
    await uses.create_index(
        [("store_id", 1), ("code_id", 1), ("phone", 1)],
        unique=True,
        partialFilterExpression={"phone": {"$exists": True}},
    )
    await uses.create_index("until", expireAfterSeconds=0)
