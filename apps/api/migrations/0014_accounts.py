"""Confirmed addresses, one-time links, messages, signs of life, and the operator's record
(FR-301 to FR-307, FR-339)."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
EMAIL = {"bsonType": "string", "minLength": 3, "maxLength": 254}
WORD = {"bsonType": "string", "minLength": 1, "maxLength": 60}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


NEW = {
    # Only the fingerprint of a link's key is here, so nobody can use what they read.
    "links": _exactly(
        {
            "_id": ID,
            "token_hash": ID,
            "kind": {"enum": ["confirm", "password", "new_email", "invite"]},
            "email": EMAIL,
            "created_at": DATE,
            "expires_at": DATE,
        },
        user_id=ID,
        used_at=DATE,
    ),
    "messages": _exactly(
        {
            "_id": ID,
            "kind": WORD,
            "email": EMAIL,
            "state": {"enum": ["waiting", "sent", "failed"]},
            "tries": {"bsonType": "int", "minimum": 0, "maximum": 10},
            "created_at": DATE,
            "next_at": DATE,
        },
        user_id=ID,
    ),
    "signs": _exactly(
        {"_id": WORD, "at": DATE}, trouble={"bsonType": "array", "maxItems": 10, "items": WORD}
    ),
    "operator_log": _exactly(
        {"_id": ID, "at": DATE, "action": WORD},
        account_id=ID,
        on_store=ID,
        reason={"bsonType": "string", "maxLength": 500},
    ),
}


async def up(database: Database) -> None:
    users = (await database["users"].options())["validator"]
    fields = users["$jsonSchema"]["properties"]
    new_field = "confirmed_at" not in fields
    fields["confirmed_at"] = DATE
    fields["language"] = {"enum": ["en", "so"]}
    await database.command("collMod", "users", validator=users)
    if new_field:
        # The operator allowed each of these addresses, so nobody is locked out.
        await database["users"].update_many(
            {"confirmed_at": {"$exists": False}}, [{"$set": {"confirmed_at": "$created_at"}}]
        )

    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        validator = {"$jsonSchema": schema}
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    await database["links"].create_index("token_hash", unique=True)
    await database["links"].create_index([("user_id", 1), ("kind", 1)])
    await database["links"].create_index("expires_at", expireAfterSeconds=0)
    await database["messages"].create_index([("state", 1), ("next_at", 1)])
    await database["messages"].create_index("created_at", expireAfterSeconds=3 * 24 * 60 * 60)
    await database["operator_log"].create_index([("account_id", 1), ("at", -1)])
