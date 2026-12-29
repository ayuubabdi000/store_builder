"""How many people looked at a store on each day. Only sums, and nobody in them (006, FR-518)."""

from store_builder.core.database import Database

WHOLE = {"bsonType": ["int", "long"], "minimum": 0}
SCHEMA = {
    "bsonType": "object",
    "required": ["_id", "store_id", "day", "delete_at"],
    "properties": {
        "_id": {"bsonType": "binData"},
        "store_id": {"bsonType": "binData"},
        "day": {"bsonType": "string", "pattern": "^20[0-9]{2}-[0-9]{2}-[0-9]{2}$"},
        **dict.fromkeys(("visitors", "looked", "carts", "orders"), WHOLE),
        "products": {"bsonType": "object", "additionalProperties": WHOLE},  # by their address
        "delete_at": {"bsonType": "date"},
    },
    "additionalProperties": False,
}


async def up(database: Database) -> None:
    validator = {"$jsonSchema": SCHEMA}
    if "visit_days" in await database.list_collection_names():
        await database.command("collMod", "visit_days", validator=validator)
    else:
        await database.create_collection("visit_days", validator=validator)
    await database["visit_days"].create_index([("store_id", 1), ("day", 1)], unique=True)
    await database["visit_days"].create_index("delete_at", expireAfterSeconds=0)
