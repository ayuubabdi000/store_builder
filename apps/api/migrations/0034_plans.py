"""What Store Builder costs, and who has paid (006, FR-533 to FR-535).

Store Builder never touches the money. Owners pay the operator, who confirms it.
"""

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


LIMITS = _exactly(dict.fromkeys(("stores", "online", "ai", "searches", "pictures"), WHOLE))
CURRENCY = {"bsonType": "string", "pattern": "^[A-Z]{3}$"}
MONTHS = {"bsonType": ["int", "long"], "minimum": 1, "maximum": 12}
AGREED = {
    "name": _text(1, 60),
    "price_minor": WHOLE,
    "currency": CURRENCY,
    "months": MONTHS,
    "limits": LIMITS,
}
NEW = {
    "plans": _exactly(
        {
            "_id": ID,
            "name": _text(1, 60),
            "limits": LIMITS,
            "state": {"enum": ["offered", "ended"]},
            "free": {"bsonType": "bool"},
            "created_at": DATE,
            "updated_at": DATE,
        },
        price_minor=WHOLE,
        currency=CURRENCY,
        months=MONTHS,
        free_days={"bsonType": ["int", "long"], "minimum": 1, "maximum": 365},
    ),
    "plan_payments": _exactly(
        {
            "_id": ID,
            "account_id": ID,
            "plan_id": ID,
            **AGREED,
            "reference": _text(1, 60),
            "state": {"enum": ["waiting", "confirmed", "refused"]},
            "at": DATE,
        },
        why=_text(1, 500),
        decided_at=DATE,
        paid_until=DATE,
    ),
}
PLAN = _exactly(
    {
        "name": _text(1, 60),
        "limits": LIMITS,
        "since": DATE,
        "paid_until": DATE,
        "warned": {"bsonType": "array", "maxItems": 4, "items": {"enum": [14, 7, 1, 0]}},
        "stopped": {"bsonType": "bool"},
    },
    # What was paid for earlier, and still runs.
    before=_exactly({"limits": LIMITS, "until": DATE}),
)
REASONS = {"enum": ["owner", "operator", "deletion", "contact", "unpaid"]}


async def up(database: Database) -> None:
    for name, new in (
        ("users", {"plan": PLAN}),
        ("settings", {"how_to_pay": _text(1, 500)}),
        ("stores", {"closed_for": {"bsonType": "array", "maxItems": 5, "items": REASONS}}),
    ):
        validator = (await database[name].options())["validator"]
        validator["$jsonSchema"]["properties"].update(new)
        await database.command("collMod", name, validator=validator)
    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        if name in existing:
            await database.command("collMod", name, validator={"$jsonSchema": schema})
        else:
            await database.create_collection(name, validator={"$jsonSchema": schema})
    await database["plans"].create_index(
        "free",
        name="one_free_plan",
        unique=True,
        partialFilterExpression={"free": True, "state": "offered"},
    )
    await database["plan_payments"].create_index(
        "account_id",
        name="one_waiting_payment",
        unique=True,
        partialFilterExpression={"state": "waiting"},
    )
    await database["plan_payments"].create_index([("account_id", 1), ("at", -1)])
    await database["plan_payments"].create_index([("state", 1), ("at", 1)])
    await database["users"].create_index(
        "plan.paid_until", partialFilterExpression={"plan.paid_until": {"$exists": True}}
    )
