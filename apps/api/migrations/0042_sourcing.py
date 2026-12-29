"""Facts about suppliers, real costs, and fresh prices (011). It only adds, for the version before.

Money is in whole cents. In all of it, a field that is missing means "not known", and never zero.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
BOOL = {"bsonType": "bool"}
INT = {"bsonType": ["int", "long"]}
WHOLE = {**INT, "minimum": 0}
ABOVE = {**INT, "minimum": 1}
PERCENT = {**INT, "minimum": 0, "maximum": 100}
CUSTOMS = {**INT, "minimum": 0, "maximum": 200}
WEIGHT = {**INT, "minimum": 1, "maximum": 1_000_000}
CURRENCY = {"bsonType": "string", "pattern": "^[A-Z]{3}$"}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


OF_A_STORE = {"_id": ID, "store_id": ID}
FACTS = _exactly(
    {"at": DATE},
    verified=BOOL,
    ready_to_ship=BOOL,
    years=PERCENT,
    score={**INT, "minimum": 0, "maximum": 500},
    count=WHOLE,
    response=PERCENT,
    on_time=PERCENT,
    delivery=_text(1, 100),
)
SOURCE = {
    "facts": FACTS,
    "reason": _text(1, 300),
    "weight_grams": WEIGHT,
    "variant_costs": {
        "bsonType": "array",
        "maxItems": 50,
        "items": _exactly({"choices": {"bsonType": "object"}, "cost_minor": ABOVE}),
    },
    "look_at": DATE,
    "looked_at": DATE,
    "asked_at": DATE,
    "now_minor": ABOVE,
    "gone_since": DATE,
}
NEW = {
    "sourcing": _exactly(
        {**OF_A_STORE, "revision": ABOVE, "updated_at": DATE},
        margin={**INT, "minimum": 1, "maximum": 90},
        kilo_minor=WHOLE,
        kilo_currency=CURRENCY,
        customs=CUSTOMS,
    ),
    "product_costs": _exactly(
        {**OF_A_STORE, "product_id": ID, "updated_at": DATE},
        own_minor=WHOLE,
        own_currency=CURRENCY,
        shipping_minor=WHOLE,
        shipping_currency=CURRENCY,
        customs=CUSTOMS,
        other_minor=WHOLE,
        weight_grams=WEIGHT,
    ),
    "source_changes": _exactly(
        {
            **OF_A_STORE,
            "product_id": ID,
            "at": DATE,
            "what": {"enum": ["dearer", "loss", "gone", "changed"]},
        },
        open={"enum": [True]},  # until the owner has seen it
        because={"enum": ["supplier", "money"]},
        before_minor=ABOVE,
        after_minor=ABOVE,
        currency=CURRENCY,
        seen_at=DATE,
        told_at=DATE,
    ),
    "exchange_rates": _exactly(
        {
            "_id": _text(10, 10),
            "made_at": DATE,
            "read_at": DATE,
            "rates": {"bsonType": "object"},
            "delete_at": DATE,
        }
    ),
    # Named by a fingerprint. It says neither who searched nor what for.
    "search_answers": _exactly(
        {"_id": ID, "found": {"bsonType": "array", "maxItems": 200}, "delete_at": DATE}
    ),
    "search_use": _exactly({"_id": _text(7, 7)}, searches=WHOLE, looks=WHOLE),
}


async def up(database: Database) -> None:
    for name, new in (
        ("product_sources", SOURCE),
        ("settings", {"looks_a_month": {**INT, "minimum": 0, "maximum": 1_000_000}}),
    ):
        validator = (await database[name].options())["validator"]
        validator["$jsonSchema"]["properties"].update(new)
        await database.command("collMod", name, validator=validator)
    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        if name in existing:
            await database.command("collMod", name, validator={"$jsonSchema": schema})
        else:
            await database.create_collection(name, validator={"$jsonSchema": schema})
    await database["sourcing"].create_index("store_id", unique=True)
    await database["product_costs"].create_index([("store_id", 1), ("product_id", 1)], unique=True)
    await database["source_changes"].create_index([("store_id", 1), ("at", -1)])
    await database["source_changes"].create_index(
        [("store_id", 1), ("product_id", 1), ("what", 1)], name="one_open_change", unique=True,
        partialFilterExpression={"open": True},
    )  # fmt: skip
    await database["product_sources"].create_index("look_at")
    for name in ("exchange_rates", "search_answers"):
        await database[name].create_index("delete_at", expireAfterSeconds=0)
