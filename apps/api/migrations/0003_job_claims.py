"""Records which worker holds a job, what it waits for, and the owner's answer."""

from typing import Any

from store_builder.core.database import Database

NEW: dict[str, Any] = {
    "requested_by": {"bsonType": "binData"},
    "claim_id": {"bsonType": ["binData", "null"]},
    "waiting_for": {"bsonType": ["string", "null"]},
    "answer": {"bsonType": ["object", "null"]},
}


async def up(database: Database) -> None:
    info = await (await database.list_collections(filter={"name": "jobs"})).next()
    validator = info["options"]["validator"]
    validator["$jsonSchema"]["properties"].update(NEW)
    await database.command("collMod", "jobs", validator=validator)
    await database["jobs"].create_index([("status", 1), ("created_at", 1)])
