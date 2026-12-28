"""Paying for a plan through a payment service (007). It only adds, for the version before."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
WHOLE = {"bsonType": ["int", "long"], "minimum": 0}
AMOUNT = {"bsonType": "string", "pattern": r"^[0-9]{1,12}(\.[0-9]{1,18})?$"}
STATES = ["new", "open", "seen", "short", "ended", "unclear", "failed", "refused", "paid"]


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
NEW = {
    "checkouts": _exactly(
        {
            "_id": ID,  # also what the service gets to know, and nothing more
            "account_id": ID,
            "plan_id": ID,
            "name": _text(1, 60),
            "price_minor": {**WHOLE, "minimum": 1},
            "currency": {"enum": ["USD"]},
            "months": {"bsonType": ["int", "long"], "minimum": 1, "maximum": 12},
            "limits": LIMITS,
            "chain": _text(1, 20),
            "token": _text(1, 20),
            "is_test": {"bsonType": "bool"},
            "state": {"enum": STATES},
            "created_at": DATE,
            "updated_at": DATE,
        },
        payment_id=_text(1, 100),
        url=_text(1, 500),
        due=AMOUNT,
        offset=AMOUNT,
        received=AMOUNT,
        tx=_text(1, 200),
        why=_text(1, 500),
        expires_at=DATE,
        look_at=DATE,
        paid_at=DATE,
        pretend={"enum": ["paid", "less", "late", "nothing"]},  # only without a real service
    ),
    "payment_events": _exactly(
        {"_id": _text(1, 300), "payment_id": _text(1, 100), "event": _text(1, 60), "at": DATE}
    ),
}
KEPT = 90 * 24 * 60 * 60  # seconds


async def up(database: Database) -> None:
    validator = (await database["plan_payments"].options())["validator"]
    validator["$jsonSchema"]["properties"].update(by={"enum": ["chainpayments"]}, checkout_id=ID)
    await database.command("collMod", "plan_payments", validator=validator)
    validator = (await database["users"].options())["validator"]
    validator["$jsonSchema"]["properties"]["plan"]["properties"]["put_back"] = {"bsonType": "bool"}
    await database.command("collMod", "users", validator=validator)

    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        if name in existing:
            await database.command("collMod", name, validator={"$jsonSchema": schema})
        else:
            await database.create_collection(name, validator={"$jsonSchema": schema})
    checkouts = database["checkouts"]
    await checkouts.create_index(
        "payment_id", unique=True, partialFilterExpression={"payment_id": {"$exists": True}}
    )
    await checkouts.create_index(
        "account_id",
        name="one_open_page",
        unique=True,
        partialFilterExpression={"state": {"$in": ["new", "open"]}},
    )
    await checkouts.create_index([("account_id", 1), ("created_at", -1)])
    await checkouts.create_index("look_at", partialFilterExpression={"look_at": {"$exists": True}})
    await database["payment_events"].create_index("at", expireAfterSeconds=KEPT)
    # The last guard: one checkout can never become two payments. The version before knows neither
    # field, so this stops nothing that it writes.
    await database["plan_payments"].create_index(
        "checkout_id",
        name="one_payment_for_a_checkout",
        unique=True,
        partialFilterExpression={"checkout_id": {"$exists": True}},
    )
    await database["users"].create_index(
        "plan.put_back", partialFilterExpression={"plan.put_back": True}
    )
