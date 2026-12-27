"""Blocks with a reason, the operator's settings, second proofs, and grants (FR-331 to FR-334)."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
WHOLE = {"bsonType": ["int", "long"], "minimum": 0}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


NUMBERS = dict.fromkeys(("stores", "online", "ai", "searches", "pictures"), WHOLE)
LIMITS = {"bsonType": "object", "properties": NUMBERS, "additionalProperties": False}
BLOCKED = _exactly({"reason": _text(1, 500), "at": DATE})
NEW = {
    "settings": _exactly(
        {"_id": {"enum": ["owners"]}, "updated_at": DATE},
        limits=LIMITS,
        sign_up={"enum": ["closed", "open"]},
    ),
    # Named by the fingerprint of the session, so a proof is for one device.
    "proofs": _exactly({"_id": ID, "until": DATE}),
    "grants": _exactly(
        {"_id": ID, "on_store": ID, "reason": _text(10, 500), "created_at": DATE,
         "expires_at": DATE}
    ),
}  # fmt: skip


async def up(database: Database) -> None:
    for name, new in (
        ("users", {"blocked": BLOCKED}),
        ("stores", {"blocked": BLOCKED}),
        (
            "leaks",
            {"notes": {"bsonType": "array", "maxItems": 100,
                       "items": _exactly({"at": DATE, "text": _text(1, 1000)})}},
        ),
        ("reports", {"note": _text(1, 500)}),
        # The last code that was used, so that each works once.
        ("server", {"_id": {"enum": ["places", "restored", "code"]}}),
    ):  # fmt: skip
        validator = (await database[name].options())["validator"]
        validator["$jsonSchema"]["properties"].update(new)
        await database.command("collMod", name, validator=validator)
    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        if name in existing:
            await database.command("collMod", name, validator={"$jsonSchema": schema})
        else:
            await database.create_collection(name, validator={"$jsonSchema": schema})
    await database["proofs"].create_index("until", expireAfterSeconds=0)
    await database["grants"].create_index("expires_at", expireAfterSeconds=0)
    await database["grants"].create_index("on_store")
    await database["operator_log"].create_index("at")
