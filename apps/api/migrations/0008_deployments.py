"""Publishing a store version, and the short time in which a new one may be tested."""

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
MAYBE_DATE = {"bsonType": ["date", "null"]}
MAYBE_TEXT = {"bsonType": ["string", "null"], "maxLength": 300}
FIELDS = {
    "_id": ID,
    "store_id": ID,
    "job_id": ID,
    "version_id": ID,
    "approval_id": ID,
    "status": {
        "enum": [
            "queued",
            "building",
            "status_unknown",
            "verifying",
            "live",
            "replaced",
            "failed",
        ]
    },
    "provider": {"bsonType": "string", "maxLength": 20},
    "provider_id": MAYBE_TEXT,  # what the hosting service calls it
    "url": MAYBE_TEXT,  # the public address, once it is live
    "error_code": MAYBE_TEXT,
    "created_at": DATE,
    "finished_at": MAYBE_DATE,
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
    if "deployments" in await database.list_collection_names():
        await database.command("collMod", "deployments", validator=validator)
    else:
        await database.create_collection("deployments", validator=validator)
    deployments = database["deployments"]
    await deployments.create_index([("store_id", 1), ("created_at", -1)])
    await deployments.create_index("job_id", unique=True)
    await deployments.create_index(
        "store_id",
        name="one_live_deployment",
        unique=True,
        partialFilterExpression={"status": "live"},
    )

    stores = (await database["stores"].options())["validator"]
    # Until then, shoppers' pages can read the catalog, although the store is not open yet.
    stores["$jsonSchema"]["properties"]["testing_until"] = MAYBE_DATE
    await database.command("collMod", "stores", validator=stores)
