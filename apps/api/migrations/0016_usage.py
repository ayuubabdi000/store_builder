"""What each owner used in a month, and what a job took from it (FR-328 to FR-330)."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
WHOLE = {"bsonType": ["int", "long"], "minimum": 0}
MONTH = {"bsonType": "string", "pattern": "^[0-9]{4}-[0-9]{2}$"}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


COUNTED = {"ai": WHOLE, "searches": WHOLE, "pictures": WHOLE}
LIMITS = _exactly({}, **COUNTED, stores=WHOLE, online=WHOLE)
USAGE = _exactly({"_id": ID, "account_id": ID, "month": MONTH, **COUNTED}, turn=WHOLE)
del LIMITS["required"]  # a list there may not be empty


async def up(database: Database) -> None:
    for name, new in (
        ("users", {"limits": LIMITS}),
        (
            "jobs",
            {
                "reserved": _exactly({"account_id": ID, "month": MONTH, **COUNTED}),
                "settled": {"bsonType": "bool"},
            },
        ),
    ):
        validator = (await database[name].options())["validator"]
        validator["$jsonSchema"]["properties"].update(new)
        await database.command("collMod", name, validator=validator)
    if "usage" in await database.list_collection_names():
        await database.command("collMod", "usage", validator={"$jsonSchema": USAGE})
    else:
        await database.create_collection("usage", validator={"$jsonSchema": USAGE})
    await database["usage"].create_index([("account_id", 1), ("month", 1)], unique=True)
    await database["jobs"].create_index("settled", partialFilterExpression={"settled": False})
