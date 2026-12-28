"""Photos of what is damaged (006, FR-525). They go with the shopper's other details."""

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
SCHEMA = {
    "bsonType": "object",
    "required": ["_id", "store_id", "order_id", "request_id", "data", "at"],
    "properties": {
        "_id": ID,
        "store_id": ID,
        "order_id": ID,
        "request_id": ID,
        "data": ID,
        "at": {"bsonType": "date"},
    },
    "additionalProperties": False,
}


async def up(database: Database) -> None:
    validator = {"$jsonSchema": SCHEMA}
    if "request_photos" in await database.list_collection_names():
        await database.command("collMod", "request_photos", validator=validator)
    else:
        await database.create_collection("request_photos", validator=validator)
    await database["request_photos"].create_index([("store_id", 1), ("order_id", 1)])
    await database["request_photos"].create_index("order_id")
    # Only how many there were. It stays when the photos are gone.
    orders = (await database["orders"].options())["validator"]
    request = orders["$jsonSchema"]["properties"]["requests"]["items"]
    request["properties"]["photos"] = {"bsonType": "int", "minimum": 1, "maximum": 3}
    await database.command("collMod", "orders", validator=orders)
