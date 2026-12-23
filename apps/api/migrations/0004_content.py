"""Brand, products, marketplace results, approvals, workflow progress, and cancelled jobs."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
TEXT = {"bsonType": "string"}
INT = {"bsonType": ["int", "long"]}
PRICE = {**INT, "minimum": 1}
OBJECT = {"bsonType": "object"}
LIST = {"bsonType": "array"}
CURRENCY = {"bsonType": "string", "minLength": 3, "maxLength": 3}
MARKETPLACE = {"enum": ["alibaba", "1688"]}


def text(high: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": 1, "maxLength": high}


def optional(rule: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [rule, {"bsonType": "null"}]}


# name: (required fields, optional fields). Every record here belongs to a store.
STORE_RECORDS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "brand_profiles": (
        {
            "revision": INT,
            "status": {"enum": ["draft", "approved", "replaced"]},
            "name": text(80),
            "tagline": text(160),
            "description": text(1000),
            "tone": OBJECT,
            "colors": OBJECT,
            "font": TEXT,
        },
        {"details": OBJECT},
    ),
    "products": (
        {
            "slug": text(140),
            "name": text(120),
            "description": text(2000),
            "price_minor": PRICE,
            "currency": CURRENCY,
            "category": text(60),
            "image": OBJECT,
            "availability": {"enum": ["available", "unavailable"]},
            "status": {"enum": ["draft", "approved", "archived"]},
            "source": {"enum": ["generated", "found", "manual"]},
            "position": INT,
        },
        {
            "attributes": {**LIST, "maxItems": 20},
            "options": {**LIST, "maxItems": 3},
            "variants": {**LIST, "maxItems": 50},
            "updated_at": DATE,
        },
    ),
    "product_sources": (
        {
            "product_id": ID,
            "marketplace": MARKETPLACE,
            "provider": TEXT,
            "listing_id": TEXT,
            "cost_minor": PRICE,
            "cost_currency": CURRENCY,
            "found_at": DATE,
        },
        {
            "url": optional(TEXT),
            "supplier_name": optional(TEXT),
            "min_quantity": optional(INT),
            "exchange_rate": optional(TEXT),  # text, so that no digits are lost
            "photo_rights_confirmed_at": optional(DATE),
        },
    ),
    "product_candidates": (
        {
            "job_id": ID,
            "marketplace": MARKETPLACE,
            "listing_id": TEXT,
            "details": OBJECT,
            "expires_at": DATE,
        },
        {},
    ),
    "search_photos": ({"job_id": ID, "data": ID, "expires_at": DATE}, {}),
    "approvals": (
        {
            "user_id": ID,
            "subject_type": {"enum": ["business_spec", "brand", "catalog", "store_version"]},
            "subject_id": ID,
            "decision": {"enum": ["approved", "rejected"]},
        },
        {},
    ),
}
JOB_FIELDS: dict[str, Any] = {
    "status": {
        "enum": ["queued", "running", "waiting_for_approval", "succeeded", "failed", "cancelled"]
    },
    "waiting_key": {"bsonType": ["string", "null"]},
    "questions": LIST,
    "plan": OBJECT,
    "handoffs": LIST,
}
UNIQUE: dict[str, list[str]] = {
    "brand_profiles": ["store_id", "revision"],
    "products": ["store_id", "slug"],
    "product_sources": ["store_id", "product_id"],
    "product_candidates": ["store_id", "job_id", "marketplace", "listing_id"],
    "approvals": ["store_id", "subject_type", "subject_id"],
}


async def up(database: Database) -> None:
    existing = await database.list_collection_names()

    async def rules(name: str, schema: dict[str, Any]) -> None:
        validator = {"$jsonSchema": {"bsonType": "object", **schema}}
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)

    for name, (required, extra) in STORE_RECORDS.items():
        always = {"_id": ID, "store_id": ID, "created_at": DATE, **required}
        await rules(
            name,
            {
                "required": list(always),
                "properties": {**always, **extra},
                "additionalProperties": False,
            },
        )
    # LangGraph decides what these hold, so only the keys used to find them are checked.
    for name, last in (("checkpoints", []), ("checkpoint_writes", ["task_id", "idx"])):
        keys = ["thread_id", "checkpoint_ns", "checkpoint_id", *last]
        found = {key: (INT if key == "idx" else TEXT) for key in keys}
        await rules(name, {"required": keys, "properties": found})
        await database[name].create_index(
            [(key, -1 if key == "checkpoint_id" else 1) for key in keys], unique=True
        )

    for name, fields in UNIQUE.items():
        await database[name].create_index([(field, 1) for field in fields], unique=True)
    await database["brand_profiles"].create_index(
        "store_id",
        name="one_approved_brand",
        unique=True,
        partialFilterExpression={"status": "approved"},
    )
    await database["products"].create_index([("store_id", 1), ("status", 1), ("position", 1)])
    await database["search_photos"].create_index([("store_id", 1), ("job_id", 1)])
    for name in ("product_candidates", "search_photos"):
        await database[name].create_index("expires_at", expireAfterSeconds=0)

    info = await (await database.list_collections(filter={"name": "jobs"})).next()
    validator = info["options"]["validator"]
    validator["$jsonSchema"]["properties"].update(JOB_FIELDS)
    await database.command("collMod", "jobs", validator=validator)
