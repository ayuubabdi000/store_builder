"""Busy stores, reserved power, and servers for one store (015). It only adds.

A place without `size` counts as one. A version from before counts places and not sizes, so reserved
power has to be switched off before going back to it. infra/server/README.md says how.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
INT = {"bsonType": ["int", "long"]}
WHOLE = {**INT, "minimum": 0}
ABOVE = {**INT, "minimum": 1}
SIZE = {**INT, "minimum": 1, "maximum": 50}
SERVER = {"bsonType": ["binData", "string"], "pattern": "^main$"}  # the pattern is for texts


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


ADDED: tuple[tuple[str, str | None, dict[str, Any]], ...] = (
    ("plans", None, {"reserved": WHOLE}),
    # What was agreed is written into the payment, so later changes do not touch it.
    ("plan_payments", None, {"reserved": WHOLE}),
    ("checkouts", None, {"reserved": WHOLE}),
    ("users", "plan", {"reserved": WHOLE}),
    # A plan that was paid before the newest one, and still runs.
    ("users", "plan.before", {"reserved": WHOLE}),
    # When somebody wanted reserved power that was not there yet.
    ("users", None, {"asked_power": DATE, "power_changed": DATE}),
    # `told_busy` is when the owner last read that reserved power would help.
    ("stores", None, {"reserved_at": DATE, "told_busy": DATE}),
    (
        "places",
        None,
        {"size": SIZE, "moving": _exactly({"server_id": SERVER, "size": SIZE, "until": DATE})},
    ),
    # When the operator was told that it is too full, and that no other one has room.
    ("servers", None, {"only_for": ID, "told_busy": DATE, "told_full": DATE}),
)
NEW = {
    "traffic_settings": _exactly(
        {"_id": {"enum": ["traffic"]}, "changed_at": DATE},
        # How many copies "reserved" is. Missing until the operator decides, and then none is sold.
        copies={**INT, "minimum": 2, "maximum": 8},
    ),
    # Sums of one minute of one store. Nothing about a person.
    "store_loads": _exactly(
        {"_id": ID, "store_id": ID, "minute": DATE, "at": DATE},
        pages=WHOLE,
        kept=WHOLE,
        made_ms=WHOLE,
        waited=WHOLE,
    ),
    "server_requests": _exactly(
        {
            "_id": ID,
            "store_id": ID,
            "state": {"enum": ["asked", "offered", "paid", "given", "refused", "ended"]},
            "created_at": DATE,
            "updated_at": DATE,
        },
        open=ID,  # the store, as long as the request is not over. So there is at most one.
        price_minor=ABOVE,
        currency={"bsonType": "string", "pattern": "^[A-Z]{3}$"},
        months={**INT, "minimum": 1, "maximum": 12},
        reference={"bsonType": "string", "minLength": 4, "maxLength": 40},
        payment_id=ID,
        server_id=SERVER,
        until=DATE,
        told_end=DATE,
        why={"bsonType": "string", "minLength": 1, "maxLength": 500},
    ),
}
WEEK = 7 * 24 * 60 * 60


async def up(database: Database) -> None:
    for name, inside, new in ADDED:
        validator = (await database[name].options())["validator"]
        schema: dict[str, Any] = validator["$jsonSchema"]
        for part in inside.split(".") if inside else ():
            schema = schema["properties"][part]
        schema["properties"].update(new)
        await database.command("collMod", name, validator=validator)
    existing = await database.list_collection_names()
    for name, rule in NEW.items():
        validator = {"$jsonSchema": rule}
        if name in existing:
            await database.command("collMod", name, validator=validator)
        else:
            await database.create_collection(name, validator=validator)
    await database["store_loads"].create_index([("store_id", 1), ("minute", 1)], unique=True)
    await database["store_loads"].create_index("at", expireAfterSeconds=WEEK)
    await database["server_requests"].create_index([("store_id", 1), ("created_at", 1)])
    await database["server_requests"].create_index(
        "open", unique=True, partialFilterExpression={"open": {"$exists": True}}
    )
