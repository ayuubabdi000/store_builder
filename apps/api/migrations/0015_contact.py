"""Who is behind a store, agreed terms, reports, and leaks (FR-322, FR-323, FR-326, FR-327)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
BOOL = {"bsonType": "bool"}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


CONTACT = _exactly(
    {"name": _text(2, 80), "email": _text(3, 254), "phone": _text(0, 16), "whatsapp": BOOL},
    updated_at=DATE,
)
TERMS = {
    "bsonType": "array",
    "maxItems": 100,
    "items": _exactly({"version": _text(1, 40), "agreed_at": DATE}),
}
NEW = {
    "reports": _exactly(
        {
            "_id": ID,
            "on_store": ID,  # not `store_id`, because it is not the owner's to see
            "reason": {
                "enum": ["fraud", "forbidden", "copied", "harmful", "personal_data", "other"]
            },
            "text": _text(1, 1000),
            "created_at": DATE,
            "state": {"enum": ["new", "kept", "blocked"]},
        },
        email=_text(3, 254),
        decided_at=DATE,
        delete_at=DATE,
    ),
    "leaks": _exactly({"_id": ID, "found_at": DATE, "what": _text(1, 2000)}),
}


async def up(database: Database) -> None:
    stores = (await database["stores"].options())["validator"]
    fields = stores["$jsonSchema"]["properties"]
    first = "contact" not in fields
    fields["contact"], fields["contact_due"] = CONTACT, DATE
    await database.command("collMod", "stores", validator=stores)
    if first:
        # Stores that are online already get time to say who is behind them.
        due = datetime.now(UTC) + timedelta(days=30)
        await database["stores"].update_many(
            {"public_access": True}, {"$set": {"contact_due": due}}
        )
    users = (await database["users"].options())["validator"]
    users["$jsonSchema"]["properties"]["terms"] = TERMS
    await database.command("collMod", "users", validator=users)

    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        validator = {"$jsonSchema": schema}
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    await database["reports"].create_index([("state", 1), ("created_at", 1)])
    await database["reports"].create_index("on_store")
    await database["reports"].create_index("delete_at", expireAfterSeconds=0)
    await database["stores"].create_index("contact_due", sparse=True)
