"""Stores that are closed for a reason, and requests to delete (FR-308 to FR-311, FR-313).

The number 0012 is kept for the store admin.
"""

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
REASONS = {"enum": ["owner", "operator", "deletion", "contact"]}
# Nothing here says who somebody is. An entry stays, so that a restored backup can be cleaned.
DELETIONS = {
    "bsonType": "object",
    "required": ["_id", "kind", "subject_id", "requested_at", "due_at", "state"],
    "properties": {
        "_id": ID,
        "kind": {"enum": ["store", "account", "shopper"]},
        "subject_id": ID,
        "requested_at": DATE,
        "due_at": DATE,
        "state": {"enum": ["waiting", "finished", "withdrawn"]},
        "finished_at": DATE,
        "address_hash": ID,
    },
    "additionalProperties": False,
}
# Notes about the server itself: the turn for its places, and that a backup was just restored.
SERVER = {
    "bsonType": "object",
    "required": ["_id", "count"],
    "properties": {
        "_id": {"enum": ["places", "restored"]},
        "count": {"bsonType": ["int", "long", "double"]},
    },
    "additionalProperties": False,
}


async def up(database: Database) -> None:
    stores = (await database["stores"].options())["validator"]
    fields = stores["$jsonSchema"]["properties"]
    fields["closed_for"] = {"bsonType": "array", "maxItems": 4, "items": REASONS}
    await database.command("collMod", "stores", validator=stores)

    existing = await database.list_collection_names()
    for name, schema in (("deletions", DELETIONS), ("server", SERVER)):
        validator = {"$jsonSchema": schema}
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    await database["deletions"].create_index([("state", 1), ("due_at", 1)])
    await database["deletions"].create_index(
        "subject_id",
        name="one_waiting_request",
        unique=True,
        partialFilterExpression={"state": "waiting"},
    )
    await database["deletions"].create_index(
        "address_hash", partialFilterExpression={"address_hash": {"$exists": True}}
    )
