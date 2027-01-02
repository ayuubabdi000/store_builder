"""Own photos, logos, and products that begin as a photo (012). It only adds.

A store without `way` began with an idea. A picture without `own` was made, or came from a supplier.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
ABOVE = {"bsonType": ["int", "long"], "minimum": 1}
COLOR = {"bsonType": "string", "pattern": "^#[0-9a-f]{6}$"}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


STORE = {
    "way": {"enum": ["own", "idea"]},
    "look": {"enum": ["strong", "soft", "calm"]},
    "photos_allowed": _exactly({"at": DATE, "user_id": ID}),  # the owner may use what they bring in
    # Since when the owner knows where photos go and wants suggestions. Null: not any more.
    "photos_to_ai": {"bsonType": ["date", "null"]},
}
IMAGE = {
    "kind": {"enum": ["brand", "product", "hero", "banner", "logo"]},
    "own": {"enum": [True]},
    "added_by": ID,
    "fingerprint": ID,  # of the file as it came, for the same photo twice
    "colors": {"bsonType": "array", "maxItems": 3, "items": COLOR},  # only of a logo
    "tone": {"enum": ["light", "dark", "mixed"]},  # whether a logo could be lost on a page
}
WORDS = {"enum": ["name", "description", "category"]}
DRAFT = _exactly(
    {
        "_id": ID,  # also the number of the later product
        "store_id": ID,
        "position": ABOVE,
        "photos": {"bsonType": "array", "minItems": 1, "maxItems": 5, "items": ID},
        "revision": ABOVE,
        "created_at": DATE,
        "updated_at": DATE,
    },
    name=_text(1, 120),
    description=_text(1, 2000),
    category=_text(1, 60),
    price_minor=ABOVE,
    options={
        "bsonType": "array",
        "maxItems": 3,
        "items": _exactly(
            {
                "name": _text(1, 60),
                "values": {
                    "bsonType": "array",
                    "minItems": 1,
                    "maxItems": 50,
                    "items": _text(1, 60),
                },
            }
        ),
    },
    suggested={"bsonType": "array", "maxItems": 3, "items": WORDS},  # still as the AI wrote them
    looked={"enum": ["done", "unclear", "failed"]},
)


async def up(database: Database) -> None:
    for name, new in (("stores", STORE), ("store_images", IMAGE)):
        validator = (await database[name].options())["validator"]
        rules = validator["$jsonSchema"]
        rules["properties"].update(new)
        if name == "store_images":  # an own photo comes without any work
            rules["required"] = [one for one in rules["required"] if one != "job_id"]
        await database.command("collMod", name, validator=validator)
    name, rule = "photo_drafts", {"$jsonSchema": DRAFT}
    if name in await database.list_collection_names():
        await database.command("collMod", name, validator=rule)
    else:
        await database.create_collection(name, validator=rule)
    await database[name].create_index([("store_id", 1), ("position", 1)])
    await database["store_images"].create_index(
        [("store_id", 1), ("fingerprint", 1)],
        name="one_photo_once",
        unique=True,
        partialFilterExpression={"fingerprint": {"$exists": True}, "status": "kept"},
    )
