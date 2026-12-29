"""Servers that payments of owners pay for (010). It only adds, for the version before.

`server_money` is a list that is only added to. Money is in whole US cents.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
BOOL = {"bsonType": "bool"}
INT = {"bsonType": ["int", "long"]}
WHOLE = {**INT, "minimum": 0}
ABOVE = {**INT, "minimum": 1}
PERCENT = {**INT, "minimum": 0, "maximum": 100}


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


SERVER = {"bsonType": ["binData", "string"], "pattern": "^main$"}  # the pattern is for texts
ITEM = _text(1, 120)
ALLOWED = _exactly({"item_id": ITEM, "data_center_id": ABOVE, "template_id": ABOVE})
OPEN = ["waits", "reserved", "sending", "paying", "bought", "setting_up", "testing", "unclear",
        "needs_owner"]  # fmt: skip
ABOUT = {"payment_id": ID, "order_id": ID, "server_id": SERVER, "by": _text(1, 40),
         "why": _text(1, 300)}  # fmt: skip
NEW = {
    # One record each. Missing means that the owner has not decided. Then nothing can be bought.
    "hosting_limits": _exactly(
        {"_id": {"enum": ["limits"]}, "on": BOOL, "updated_at": DATE},
        share={**INT, "minimum": 1, "maximum": 100},
        tax={**INT, "minimum": 0, "maximum": 50},
        highest_price=ABOVE,
        highest_month=ABOVE,
        allowed=_list(ALLOWED, 20),
        most_places={**INT, "minimum": 1, "maximum": 50},
        grace_days={**INT, "minimum": 0, "maximum": 60},
    ),
    "hosting_money": _exactly(
        {"_id": {"enum": ["money"]}, "free": INT, "reserved": WHOLE, "turn": WHOLE}
    ),
    "hosting_offers": _exactly(
        {
            "_id": {"enum": ["offers"]},
            "at": DATE,
            "offers": _list({"bsonType": "object"}, 200),
            "data_centers": _list({"bsonType": "object"}, 100),
            "templates": _list({"bsonType": "object"}, 500),
        }
    ),
    "server_money": _exactly(
        {
            "_id": ID,
            "key": _text(1, 200),
            "turn": ABOVE,
            "at": DATE,
            "what": {"enum": ["in", "by_hand", "reserved", "freed", "spent", "back"]},
            "amount": ABOVE,
            "free_after": INT,
            "reserved_after": WHOLE,
        },
        **ABOUT,
    ),
    "servers": _exactly(
        {
            "_id": SERVER,
            "state": {
                "enum": ["setting_up", "testing", "ready", "draining", "lost", "broken", "ended"]
            },
            "most": {**INT, "minimum": 0, "maximum": 50},
            "used": WHOLE,
            "created_at": DATE,
        },
        name=_text(1, 80),
        address=_text(3, 200),
        provider_id=ABOVE,
        subscription_id=_text(1, 80),
        memory_mb=ABOVE,
        disk_mb=ABOVE,
        cpus=ABOVE,
        monthly=ABOVE,
        paid_until=DATE,
        seen_at=DATE,
        trouble=_text(1, 80),
    ),
    "places": _exactly(
        {"_id": ID, "server_id": SERVER, "state": {"enum": ["kept", "used"]}, "at": DATE},
        kept_until=DATE,
    ),
    "server_looks": _exactly(
        {
            "_id": ID,
            "server_id": SERVER,
            "at": DATE,
            "delete_at": DATE,
            "memory": PERCENT,
            "disk": PERCENT,
            "load": WHOLE,
            "open": WHOLE,
        }
    ),
    "server_orders": _exactly(
        {
            "_id": ID,
            "kind": {"enum": ["buy", "renew"]},
            "state": {"enum": [*OPEN, "done", "refused", "ended"]},
            "item_id": ITEM,
            "price": ABOVE,
            "needed": ABOVE,
            "hostname": _text(4, 60),
            "tries": WHOLE,
            "created_at": DATE,
            "updated_at": DATE,
        },
        open=_text(1, 60),  # "buy", or "renew:<server>". Missing once it is over.
        server_id=SERVER,
        data_center_id=ABOVE,
        template_id=ABOVE,
        held=WHOLE,  # what is still reserved for it
        total=ABOVE,
        known=_list(_text(1, 80), 1000),
        subscription_id=_text(1, 80),
        provider_id=ABOVE,
        look_at=DATE,
        claimed_until=DATE,
        sent_at=DATE,
        script=BOOL,  # one with a secret may still lie at the provider
        setups=WHOLE,  # how often setting up has failed
        why=_text(1, 300),
        approved_by=_text(1, 40),
        approved_at=DATE,
    ),
    "waiting_owners": _exactly(
        {"_id": ID, "at": DATE, "paid": BOOL},
        told_at=DATE,
        # The version that goes online by itself as soon as there is a place.
        publish=_exactly({"store_id": ID, "version_id": ID, "at": DATE}),
    ),
}


async def up(database: Database) -> None:
    existing = await database.list_collection_names()
    for name, schema in NEW.items():
        if name in existing:
            await database.command("collMod", name, validator={"$jsonSchema": schema})
        else:
            await database.create_collection(name, validator={"$jsonSchema": schema})
    # Written once, whatever is repeated.
    await database["server_money"].create_index("key", unique=True)
    await database["server_money"].create_index([("turn", -1)], unique=True)
    # One open purchase at all, and one open renewal for each server.
    await database["server_orders"].create_index(
        "open", name="one_open_order", unique=True,
        partialFilterExpression={"open": {"$exists": True}},
    )  # fmt: skip
    await database["server_orders"].create_index("hostname", unique=True)
    await database["server_orders"].create_index([("created_at", -1)])
    await database["places"].create_index("server_id")
    await database["server_looks"].create_index([("server_id", 1), ("at", -1)])
    await database["server_looks"].create_index("delete_at", expireAfterSeconds=0)
