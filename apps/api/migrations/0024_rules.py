"""What may not be sold, and questions for the operator (006, FR-501 to FR-504).

It only adds to the rules that are there. Every older record stays valid. The first list is written
only if there is none, so that repeating this never undoes what the operator has changed.
"""

from datetime import UTC, datetime
from typing import Any

from store_builder.core.database import Database
from store_builder.trust.rules import first_records

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


WORDS = {"bsonType": "array", "maxItems": 100, "items": _text(1, 60)}
BOTH = _exactly({"en": _text(1, 500), "so": _text(1, 500)})
NEW = {
    "rules": _exactly(
        {
            "_id": ID,
            "name": BOTH,
            "text": BOTH,
            "clear": WORDS,
            "unclear": WORDS,
            "except": WORDS,
            "on": {"bsonType": "bool"},
            "revision": {"bsonType": "int", "minimum": 1},
            "changed_at": DATE,
        }
    ),
    "reviews": _exactly(
        {
            "_id": ID,
            "on_store": ID,  # not `store_id`, because it is the operator's to see
            "about": {"enum": ["brief", "product"]},
            "product_id": {"bsonType": ["binData", "null"]},
            "rule_id": ID,
            "found": _text(0, 200),
            "by": {"enum": ["word", "agent", "new_rule"]},
            "state": {"enum": ["waiting", "allowed", "refused"]},
            "at": DATE,
        },
        objection=_text(1, 500),
        answer=_text(1, 500),
        decided_at=DATE,
    ),
}


async def up(database: Database) -> None:
    there = await database.list_collection_names()
    for name, schema in NEW.items():
        validator = {"$jsonSchema": schema}
        if name in there:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    server = (await database["server"].options())["validator"]
    places = ["places", "restored", "code", "rules"]  # the last change of a rule that was followed
    server["$jsonSchema"]["properties"]["_id"] = {"enum": places}
    await database.command("collMod", "server", validator=server)
    products = (await database["products"].options())["validator"]
    products["$jsonSchema"]["properties"]["held"] = ID
    await database.command("collMod", "products", validator=products)
    # One question for each store, rule, and subject.
    await database["reviews"].create_index(
        [("on_store", 1), ("rule_id", 1), ("about", 1), ("product_id", 1)], unique=True
    )
    await database["reviews"].create_index([("state", 1), ("at", 1)])
    if await database["rules"].find_one({}) is None:
        await database["rules"].insert_many(first_records(datetime.now(UTC)))
