"""Store configurations, and the store versions made from them."""

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
NUMBER = {"bsonType": ["int", "long"], "minimum": 1}
MAYBE_ID = {"bsonType": ["binData", "null"]}
SHARED = {"_id": ID, "store_id": ID, "job_id": MAYBE_ID, "created_at": DATE}
RECORDS = {
    "store_configs": {
        **SHARED,
        "revision": NUMBER,
        "schema_version": NUMBER,
        "settings": {"bsonType": "object"},
    },
    "store_versions": {
        **SHARED,
        "number": NUMBER,
        "storefront_commit": {"bsonType": "string", "minLength": 7, "maxLength": 64},
        "config_id": ID,
        "patch": {"bsonType": "string", "maxLength": 300_000},  # empty for the standard design
        "catalog_snapshot": {"bsonType": "array", "maxItems": 100},
        "checksum": {"bsonType": "string", "pattern": "^[0-9a-f]{64}$"},
    },
}


async def up(database: Database) -> None:
    existing = await database.list_collection_names()
    for name, fields in RECORDS.items():
        validator = {
            "$jsonSchema": {
                "bsonType": "object",
                "required": list(fields),
                "properties": fields,
                "additionalProperties": False,
            }
        }
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    await database["store_configs"].create_index([("store_id", 1), ("revision", 1)], unique=True)
    await database["store_versions"].create_index([("store_id", 1), ("number", 1)], unique=True)
