"""States of orders, and the stock of a store (specs/003-store-admin, FR-201, FR-213).

It was written after 0018. So it only adds to the rules that are there, and never replaces them.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
MAYBE_ID = {"bsonType": ["binData", "null"]}
DATE = {"bsonType": "date"}


def _exactly(**fields: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(fields),
        "properties": fields,
        "additionalProperties": False,
    }


# None of these is required, because older orders do not have them.
ORDER = {
    "state": {"enum": ["new", "done", "canceled"]},
    "revision": {"bsonType": "int", "minimum": 1},
    "state_changed_at": DATE,
    "stock_taken": {
        "bsonType": "array",
        "maxItems": 100,
        "items": _exactly(
            product_id=ID,
            variant_id=MAYBE_ID,
            quantity={"bsonType": "int", "minimum": 1, "maximum": 20},
        ),
    },
}
STOCK = _exactly(
    _id=ID,
    store_id=ID,
    product_id=ID,
    variant_id=MAYBE_ID,
    quantity={"bsonType": "int", "minimum": 0, "maximum": 99_999},
    updated_at=DATE,
)


async def up(database: Database) -> None:
    validator = (await database["orders"].options())["validator"]
    validator["$jsonSchema"]["properties"].update(ORDER)
    await database.command("collMod", "orders", validator=validator)
    stock = {"$jsonSchema": STOCK}
    if "stock" in await database.list_collection_names():
        await database.command("collMod", "stock", validator=stock)
    else:
        await database.create_collection("stock", validator=stock)
    await database["orders"].create_index([("store_id", 1), ("state", 1), ("number", 1)])
    await database["orders"].create_index([("store_id", 1), ("created_at", 1)])
    await database["orders"].create_index(
        [("store_id", 1), ("customer_email", 1)],
        partialFilterExpression={"customer_email": {"$type": "string"}},
    )
    await database["stock"].create_index(
        [("store_id", 1), ("product_id", 1), ("variant_id", 1)], unique=True
    )
