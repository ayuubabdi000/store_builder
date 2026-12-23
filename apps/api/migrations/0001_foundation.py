"""Accounts, workspaces, stores, briefs, jobs, and events."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
TEXT = {"bsonType": "string"}
INT = {"bsonType": ["int", "long"]}
UNFINISHED = ["queued", "running", "waiting_for_approval"]


def text(low: int, high: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": low, "maxLength": high}


def optional(rule: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [rule, {"bsonType": "null"}]}


# name: (required fields, optional fields)
COLLECTIONS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "users": ({"email": text(3, 254), "password_hash": TEXT, "created_at": DATE}, {}),
    "sessions": ({"user_id": ID, "token_hash": ID, "created_at": DATE, "expires_at": DATE}, {}),
    "rate_limits": ({"count": INT, "expires_at": DATE}, {}),
    "workspaces": ({"owner_id": ID, "name": text(1, 80), "created_at": DATE}, {}),
    "stores": (
        {
            "workspace_id": ID,
            "public_id": TEXT,
            "status": {"enum": ["draft", "provisioned", "live"]},
            "public_access": {"bsonType": "bool"},
            "created_at": DATE,
        },
        {
            "currency": optional(text(3, 3)),
            "current_version_id": optional(ID),
            "live_deployment_id": optional(ID),
        },
    ),
    "briefs": (
        {"store_id": ID, "updated_at": DATE},
        {
            # Limits on a finished brief are checked by the API, because drafts may be incomplete.
            "description": optional(text(0, 2000)),
            "category": optional(TEXT),
            "target_customers": optional(TEXT),
            "business_name": optional(TEXT),
            "style": optional(TEXT),
            "currency": optional(text(3, 3)),
            "summary": optional({"bsonType": "object"}),
            "summary_confirmed_at": optional(DATE),
        },
    ),
    "jobs": (
        {
            "store_id": ID,
            "kind": TEXT,
            "status": {"enum": [*UNFINISHED, "succeeded", "failed"]},
            "attempts": INT,
            "created_at": DATE,
        },
        {
            "workflow_version": INT,
            "steps": {"bsonType": "array"},
            "usage": {"bsonType": "object"},
            "error_code": optional(TEXT),
            "claimed_until": optional(DATE),
            "finished_at": optional(DATE),
        },
    ),
    "events": (
        {"store_id": ID, "type": TEXT, "created_at": DATE},
        {"user_id": optional(ID), "job_id": optional(ID), "details": {"bsonType": "object"}},
    ),
}


async def up(database: Database) -> None:
    existing = await database.list_collection_names()
    for name, (required, extra) in COLLECTIONS.items():
        schema = {
            "bsonType": "object",
            "required": ["_id", *required],
            "properties": {"_id": ID, **required, **extra},
            "additionalProperties": False,
        }
        validator = {"$jsonSchema": schema}
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)

    await database["users"].create_index("email", unique=True)
    await database["sessions"].create_index("token_hash", unique=True)
    await database["sessions"].create_index("user_id")
    for name in ("sessions", "rate_limits"):
        await database[name].create_index("expires_at", expireAfterSeconds=0)
    await database["workspaces"].create_index("owner_id")
    await database["stores"].create_index("workspace_id", unique=True)
    await database["stores"].create_index("public_id", unique=True)
    await database["briefs"].create_index("store_id", unique=True)
    await database["jobs"].create_index([("store_id", 1), ("created_at", -1)])
    await database["jobs"].create_index(
        "store_id",
        name="one_unfinished_job",
        unique=True,
        partialFilterExpression={"status": {"$in": UNFINISHED}},
    )
    await database["jobs"].create_index([("status", 1), ("claimed_until", 1)])
    await database["events"].create_index([("store_id", 1), ("created_at", 1)])
    await database["events"].create_index([("store_id", 1), ("job_id", 1)])
