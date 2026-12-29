"""Credits for AI work, and what that work costs (008). It only adds, for the version before.

`credit_changes` is a list that is only added to. `job_costs` names no account and no store.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
INT = {"bsonType": ["int", "long"]}
WHOLE = {**INT, "minimum": 0}
CREDITS = {**INT, "minimum": 1, "maximum": 100_000}
CENTS = {**INT, "minimum": 1}
AMOUNT = {"bsonType": "string", "pattern": r"^[0-9]{1,12}(\.[0-9]{1,18})?$"}
STATES = ["new", "open", "seen", "short", "ended", "unclear", "failed", "refused", "paid"]
WORK = {"bsonType": "string", "pattern": "^[a-z_]{1,40}$"}  # a name in jobs/registry.py


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


def _list(items: dict[str, Any], most: int) -> dict[str, Any]:
    return {"bsonType": "array", "maxItems": most, "items": items}


PURSE = _exactly(
    {
        "id": ID,
        "kind": {"enum": ["month", "bought", "given"]},
        "left": WHOLE,
        "began": DATE,
        "until": DATE,
    }
)
NEW = {
    "credits": _exactly({"_id": ID, "purses": _list(PURSE, 100), "turn": WHOLE}),
    "credit_changes": _exactly(
        {
            "_id": ID,
            "key": _text(1, 200),
            "account_id": ID,
            "turn": {**INT, "minimum": 1},  # 1, 2, 3 for each account, without a gap
            "at": DATE,
            "what": {"enum": ["month", "bought", "given", "removed", "held", "back", "ended"]},
            "amount": {**INT, "not": {"enum": [0]}},
            "after": WHOLE,
        },
        job_id=ID,
        on_store=ID,  # not `store_id`, because the list belongs to the account
        work=WORK,
        by=ID,
        why=_text(1, 500),
    ),
    "credit_months": _exactly(
        {
            "_id": _text(1, 100),
            "account_id": ID,
            "amount": CREDITS,
            "begins": DATE,
            "ends": DATE,
            "opened": {"bsonType": "bool"},
        }
    ),
    "prices": _exactly(
        {
            "_id": ID,
            "begins": DATE,
            "created_at": DATE,
            "credits": {
                "bsonType": "object",
                "additionalProperties": {**INT, "minimum": 0, "maximum": 1000},
            },
        }
    ),
    # In millionths of a dollar. `input` and `output` are for a million tokens.
    "provider_costs": _exactly(
        {
            "_id": ID,
            "begins": DATE,
            "input": WHOLE,
            "output": WHOLE,
            "search": WHOLE,
            "picture": WHOLE,
        }
    ),
    "job_costs": _exactly(
        {
            "_id": ID,
            "month": {"bsonType": "string", "pattern": "^[0-9]{4}-[0-9]{2}$"},
            "kind": WORK,
            "ended": {"enum": ["succeeded", "failed", "cancelled"]},
            "credits": WHOLE,
            "input": WHOLE,
            "output": WHOLE,
            "searches": WHOLE,
            "pictures": WHOLE,
        },
        cost=WHOLE,  # missing until the operator has said what the providers charge
    ),
    "credit_payments": _exactly(
        {
            "_id": ID,
            "account_id": ID,
            "credits": CREDITS,
            "price_minor": CENTS,
            "currency": {"bsonType": "string", "pattern": "^[A-Z]{3}$"},
            "reference": _text(1, 60),
            "state": {"enum": ["waiting", "confirmed", "refused"]},
            "at": DATE,
        },
        why=_text(1, 500),
        decided_at=DATE,
        by={"enum": ["chainpayments"]},
        checkout_id=ID,
    ),
    "credit_checkouts": _exactly(
        {
            "_id": ID,
            "account_id": ID,
            "credits": CREDITS,
            "price_minor": CENTS,
            "currency": {"enum": ["USD"]},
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
        pretend={"enum": ["paid", "less", "late", "nothing"]},
    ),
}
HELD = _list(_exactly({"id": ID, "amount": CREDITS}), 100)
PACK = _exactly(
    {
        "credits": CREDITS,
        "price_minor": CENTS,
        "currency": {"bsonType": "string", "pattern": "^[A-Z]{3}$"},
    }
)


async def up(database: Database) -> None:
    for name, inside, new in (
        ("plans", None, {"credits": WHOLE}),
        # What was agreed is written into the payment, so later changes do not touch it.
        ("plan_payments", None, {"credits": WHOLE}),
        ("checkouts", None, {"credits": WHOLE}),
        ("users", "plan", {"credits": WHOLE}),
        # The last message about the day: which day, and how many days before it.
        ("users", None, {"credits_told": _exactly({"day": DATE, "left": WHOLE})}),
        ("jobs", "reserved", {"credits": WHOLE, "purses": HELD}),
        ("settings", None, {"credits_from": DATE, "pack": PACK, "example": ID}),
    ):
        validator = (await database[name].options())["validator"]
        schema = validator["$jsonSchema"]
        (schema["properties"][inside] if inside else schema)["properties"].update(new)
        await database.command("collMod", name, validator=validator)

    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        if name in existing:
            await database.command("collMod", name, validator={"$jsonSchema": schema})
        else:
            await database.create_collection(name, validator={"$jsonSchema": schema})

    # The same change can never be written twice. Everything that repeats is safe through this.
    await database["credit_changes"].create_index("key", unique=True)
    await database["credit_changes"].create_index([("account_id", 1), ("turn", -1)], unique=True)
    await database["credit_changes"].create_index(
        "job_id", partialFilterExpression={"job_id": {"$exists": True}}
    )
    await database["credit_months"].create_index([("opened", 1), ("begins", 1)])
    await database["credit_months"].create_index("account_id")
    await database["credits"].create_index("purses.until")
    await database["prices"].create_index([("begins", -1)])
    await database["provider_costs"].create_index([("begins", -1)])
    await database["job_costs"].create_index([("month", 1), ("kind", 1)])
    await database["jobs"].create_index(
        "finished_at", partialFilterExpression={"finished_at": {"$type": "date"}}
    )

    payments, checkouts = database["credit_payments"], database["credit_checkouts"]
    await payments.create_index(
        "account_id",
        name="one_waiting_payment",
        unique=True,
        partialFilterExpression={"state": "waiting"},
    )
    await payments.create_index([("account_id", 1), ("at", -1)])
    await payments.create_index([("state", 1), ("at", 1)])
    await payments.create_index(
        "checkout_id",
        name="one_payment_for_a_checkout",
        unique=True,
        partialFilterExpression={"checkout_id": {"$exists": True}},
    )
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
