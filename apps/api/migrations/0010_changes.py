"""What owners asked to change, and what came of it (FR-027)."""

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
MAYBE_ID = {"bsonType": ["binData", "null"]}
DATE = {"bsonType": "date"}
MAYBE_DATE = {"bsonType": ["date", "null"]}
FIELDS = {
    "_id": ID,
    "store_id": ID,
    "job_id": ID,
    "base_version_id": MAYBE_ID,  # none for the first design of a new store
    "request": {"bsonType": "string", "maxLength": 500},
    "status": {
        "enum": [
            "generating",
            "checking",
            "ready",
            "accepted",
            "discarded",
            "failed",
            "refused",
            "no_change",
        ]
    },
    "summary": {"bsonType": "string", "maxLength": 1000},  # or why it was refused
    "notes": {"bsonType": "array", "maxItems": 10},  # what could not be done
    "design": {"bsonType": ["object", "null"]},
    "check_results": {"bsonType": "array", "maxItems": 10},
    "diff": {"bsonType": "string", "maxLength": 600_000},  # from the version it started with
    # Together these make the changed store, exactly as in a store version.
    "storefront_commit": {"bsonType": "string", "maxLength": 64},
    "config_id": MAYBE_ID,
    "patch": {"bsonType": "string", "maxLength": 300_000},
    "checksum": {"bsonType": "string", "maxLength": 64},
    "created_at": DATE,
    "decided_at": MAYBE_DATE,
}


async def up(database: Database) -> None:
    validator = {
        "$jsonSchema": {
            "bsonType": "object",
            "required": list(FIELDS),
            "properties": FIELDS,
            "additionalProperties": False,
        }
    }
    if "change_requests" in await database.list_collection_names():
        await database.command("collMod", "change_requests", validator=validator)
    else:
        await database.create_collection("change_requests", validator=validator)
    changes = database["change_requests"]
    await changes.create_index([("store_id", 1), ("created_at", -1)])
    await changes.create_index("job_id", unique=True)
