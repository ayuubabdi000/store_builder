"""Public reviews of products, only from real orders (006, FR-527 to FR-529)."""

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}


def _text(least: int, most: int) -> dict[str, object]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


SCHEMA = {
    "bsonType": "object",
    "required": [
        "_id", "store_id", "product_id", "order_id", "stars", "text", "language", "state", "at",
    ],
    "properties": {
        "_id": ID,
        "store_id": ID,
        "product_id": ID,
        "order_id": ID,
        "stars": {"bsonType": "int", "minimum": 1, "maximum": 5},
        "text": _text(0, 1000),
        "language": {"enum": ["en", "so"]},
        "state": {"enum": ["shown", "removed"]},
        "at": DATE,
        "reply": {
            "bsonType": "object",
            "required": ["text", "at"],
            "properties": {"text": _text(1, 1000), "at": DATE},
            "additionalProperties": False,
        },
        "report": {
            "bsonType": "object",
            "required": ["reason", "at", "state"],
            "properties": {
                "reason": {"enum": ["insult", "names_somebody", "no_review"]},
                "at": DATE,
                "state": {"enum": ["waiting", "kept", "removed"]},
                "why": _text(1, 500),  # both sides read it
                "decided_at": DATE,
            },
            "additionalProperties": False,
        },
    },
    "additionalProperties": False,
}  # fmt: skip


async def up(database: Database) -> None:
    validator = {"$jsonSchema": SCHEMA}
    if "product_reviews" in await database.list_collection_names():
        await database.command("collMod", "product_reviews", validator=validator)
    else:
        await database.create_collection("product_reviews", validator=validator)
    reviews = database["product_reviews"]
    await reviews.create_index([("store_id", 1), ("order_id", 1), ("product_id", 1)], unique=True)
    await reviews.create_index([("store_id", 1), ("product_id", 1), ("at", -1)])
    await reviews.create_index(
        "report.state", partialFilterExpression={"report.state": {"$exists": True}}
    )
