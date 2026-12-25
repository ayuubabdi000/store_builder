"""Shopping carts and unpaid test orders (FR-037 to FR-041)."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
MAYBE_ID = {"bsonType": ["binData", "null"]}
DATE = {"bsonType": "date"}
MAYBE_DATE = {"bsonType": ["date", "null"]}
TEXT = {"bsonType": "string", "maxLength": 1000}
MONEY = {"bsonType": ["int", "long"], "minimum": 0}
QUANTITY = {"bsonType": "int", "minimum": 1, "maximum": 20}


def _exactly(**fields: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(fields),
        "properties": fields,
        "additionalProperties": False,
    }


# A cart holds no price, so an old or changed one can never be used.
CARTS = _exactly(
    _id=ID,
    store_id=ID,
    token_hash=ID,
    status={"enum": ["open", "ordered"]},
    revision={"bsonType": "int"},
    items={
        "bsonType": "array",
        "maxItems": 100,
        "items": _exactly(product_id=ID, variant_id=MAYBE_ID, quantity=QUANTITY),
    },
    created_at=DATE,
    expires_at=DATE,
)
# There is no field for a payment, a card, or an address, and each order is a test.
ORDERS = _exactly(
    _id=ID,
    store_id=ID,
    cart_id=ID,
    number={"bsonType": "int", "minimum": 1},
    is_test={"enum": [True]},
    customer_name={"bsonType": ["string", "null"], "maxLength": 80},
    customer_email={"bsonType": ["string", "null"], "maxLength": 254},
    details_until=MAYBE_DATE,  # when the name and email address are deleted
    currency=TEXT,
    items={
        "bsonType": "array",
        "minItems": 1,
        "maxItems": 100,
        "items": _exactly(
            product_id=ID,
            variant_id=MAYBE_ID,
            product_name=TEXT,
            variant_label=TEXT,
            unit_price_minor=MONEY,
            quantity=QUANTITY,
            line_total_minor=MONEY,
        ),
    },
    total_minor=MONEY,
    created_at=DATE,
)


async def up(database: Database) -> None:
    existing = await database.list_collection_names()
    for name, schema in (("carts", CARTS), ("orders", ORDERS)):
        validator = {"$jsonSchema": schema}
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    await database["carts"].create_index([("store_id", 1), ("token_hash", 1)], unique=True)
    # The database deletes a cart by itself, about a minute after its time.
    await database["carts"].create_index("expires_at", expireAfterSeconds=0)
    await database["orders"].create_index([("store_id", 1), ("number", 1)], unique=True)
    await database["orders"].create_index("cart_id", unique=True)
    await database["orders"].create_index("details_until")
