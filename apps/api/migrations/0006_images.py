"""Store pictures: drafts, and what their owner kept."""

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
TEXT = {"bsonType": "string", "minLength": 1, "maxLength": 300}
BOOL = {"bsonType": "bool"}
SIDE = {"bsonType": ["int", "long"], "minimum": 1, "maximum": 4096}
MAYBE_ID = {"bsonType": ["binData", "null"]}
REQUIRED = {
    "_id": ID,
    "store_id": ID,
    "job_id": ID,
    "kind": {"enum": ["brand", "product", "hero", "banner"]},
    "product_id": MAYBE_ID,
    "status": {"enum": ["draft", "kept", "discarded"]},
    "current": BOOL,  # the one that its place shows now
    "alt": TEXT,
    "width": SIDE,
    "height": SIDE,
    "source_image_id": MAYBE_ID,
    "from_supplier": BOOL,  # a supplier's photo, or made from one
    "is_example": BOOL,
    "created_at": DATE,
}
OPTIONAL = {"data": ID, "kept_at": DATE}  # a discarded picture has no data any more


async def up(database: Database) -> None:
    validator = {
        "$jsonSchema": {
            "bsonType": "object",
            "required": list(REQUIRED),
            "properties": {**REQUIRED, **OPTIONAL},
            "additionalProperties": False,
        }
    }
    if "store_images" in await database.list_collection_names():
        await database.command("collMod", "store_images", validator=validator)
    else:
        await database.create_collection("store_images", validator=validator)
    images = database["store_images"]
    spot = [("store_id", 1), ("kind", 1), ("product_id", 1)]
    for name, only in (("one_draft", {"status": "draft"}), ("one_in_use", {"current": True})):
        await images.create_index(spot, name=name, unique=True, partialFilterExpression=only)
