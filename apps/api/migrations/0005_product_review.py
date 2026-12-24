"""What the product review and product search pages need."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
TEXT = {"bsonType": "string"}
BOOL = {"bsonType": "bool"}
INT = {"bsonType": ["int", "long"], "minimum": 1}


def optional(rule: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [rule, {"bsonType": "null"}]}


NEW_FIELDS: dict[str, dict[str, Any]] = {
    "products": {
        "revision": INT,
        "job_id": optional(ID),  # the job that made it
        "suggested": BOOL,  # made by a job for the whole plan, so another run may replace it
        "replaces": BOOL,  # its approval retires the approved suggestions before it
        "is_example": BOOL,
        "needs": {"bsonType": "array", "items": {"enum": ["size"]}},
        "notes": {"bsonType": "array", "maxItems": 10, "items": TEXT},
    },
    "product_sources": {"photo_url": optional(TEXT)},
    "search_photos": {"token_hash": optional(ID), "link_expires_at": optional(DATE)},
    "jobs": {"input": {"bsonType": "object"}},
}


async def up(database: Database) -> None:
    for name, fields in NEW_FIELDS.items():
        info = await (await database.list_collections(filter={"name": name})).next()
        validator = info["options"]["validator"]
        validator["$jsonSchema"]["properties"].update(fields)
        await database.command("collMod", name, validator=validator)
    await database["products"].create_index([("store_id", 1), ("job_id", 1)])
    await database["search_photos"].create_index(
        "token_hash", unique=True, partialFilterExpression={"token_hash": {"$type": "binData"}}
    )
