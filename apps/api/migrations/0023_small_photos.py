"""Photos in the size that a screen needs (006, FR-505). It adds a collection, and changes none."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
FIELDS: dict[str, Any] = {
    "_id": ID,
    "store_id": ID,
    "image_id": ID,
    "width": {"enum": [160, 400, 800, 1200]},
    "data": {"bsonType": "binData"},
    "created_at": {"bsonType": "date"},
}
SCHEMA = {
    "bsonType": "object",
    "required": list(FIELDS),
    "properties": FIELDS,
    "additionalProperties": False,
}


async def up(database: Database) -> None:
    validator = {"$jsonSchema": SCHEMA}
    if "image_sizes" in await database.list_collection_names():
        await database.command("collMod", "image_sizes", validator=validator)
    else:
        await database.create_collection("image_sizes", validator=validator)
    await database["image_sizes"].create_index(
        [("store_id", 1), ("image_id", 1), ("width", 1)], unique=True
    )
