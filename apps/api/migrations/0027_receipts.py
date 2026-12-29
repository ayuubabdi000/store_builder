"""Receipts with tax (006, FR-512 to FR-515). Older orders stay valid, and get no receipt later."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
MONEY = {"bsonType": ["int", "long"], "minimum": 0, "maximum": 1_000_000_000_000}
RATE = {"bsonType": "int", "minimum": 0, "maximum": 5_000}  # hundredths of a percent
NUMBER = {"bsonType": "int", "minimum": 1}
BOOL = {"bsonType": "bool"}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


def _list(most: int, items: dict[str, Any]) -> dict[str, Any]:
    return {"bsonType": "array", "maxItems": most, "items": items}


TAX = _exactly({"rate": RATE, "number": _text(0, 40), "address": _text(0, 300)})
COMPANY = _exactly({"name": _text(1, 120), "number": _text(0, 40)})
RECEIPT = _exactly(
    {
        "_id": ID,
        "store_id": ID,
        "number": NUMBER,
        "kind": {"enum": ["paid", "back"]},
        "order_id": ID,
        "order_number": NUMBER,
        "currency": _text(3, 3),
        "seller": _exactly(
            {"name": _text(0, 80), "address": _text(0, 300), "number": _text(0, 40)}
        ),
        "lines": _list(
            100,
            _exactly(
                {
                    "name": _text(1, 1000),
                    "label": _text(0, 1000),
                    "quantity": NUMBER,
                    "unit_minor": MONEY,
                    "total_minor": MONEY,
                    "tax_free": BOOL,
                }
            ),
        ),
        "discount_minor": MONEY,
        "delivery_minor": MONEY,
        "total_minor": MONEY,
        "taxes": _list(2, _exactly({"rate": RATE, "amount_minor": MONEY, "tax_minor": MONEY})),
        "paid_with": _text(0, 60),  # empty means cash
        "at": DATE,
    },
    code=_text(3, 20),
    company=COMPANY,
    missing_minor=MONEY,
    of=NUMBER,  # the receipt that this paper belongs to
)


async def _change(database: Database, name: str, fields: dict[str, Any], line: Any = None) -> None:
    validator = (await database[name].options())["validator"]
    properties = validator["$jsonSchema"]["properties"]
    properties.update(fields)
    if line:
        properties["items"]["items"]["properties"].update(line)
    await database.command("collMod", name, validator=validator)


async def up(database: Database) -> None:
    await _change(database, "products", {"tax_free": BOOL})
    await _change(database, "selling", {"tax": TAX})
    # The last number, so that no receipt is ever left out.
    await _change(database, "stores", {"receipts": {"bsonType": "int", "minimum": 0}})
    await _change(database, "orders", {"tax_rate": RATE, "company": COMPANY}, {"tax_free": BOOL})
    validator = {"$jsonSchema": RECEIPT}
    if "receipts" in await database.list_collection_names():
        await database.command("collMod", "receipts", validator=validator)
    else:
        await database.create_collection("receipts", validator=validator)
    receipts = database["receipts"]
    await receipts.create_index([("store_id", 1), ("number", 1)], unique=True)
    await receipts.create_index(
        [("store_id", 1), ("order_id", 1)],
        name="one_paid",
        unique=True,
        partialFilterExpression={"kind": "paid"},
    )
    await receipts.create_index([("store_id", 1), ("at", 1)])
