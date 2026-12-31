"""Sending through Lettr, deleting a store at once, and newsletters (013). It only adds.

Nobody can be told from what is kept about sending: days have only numbers, and of an address that
does not work only a fingerprint is there.
"""

from datetime import timedelta
from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
WHOLE = {"bsonType": ["int", "long"], "minimum": 0}
WORD = {"bsonType": "string", "minLength": 1, "maxLength": 60}
KEY = {"bsonType": "string", "minLength": 32, "maxLength": 64}
EMAIL = {"bsonType": "string", "minLength": 3, "maxLength": 254}


def _text(least: int, most: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": least, "maxLength": most}


def _exactly(required: dict[str, Any], **optional: Any) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": list(required),
        "properties": {**required, **optional},
        "additionalProperties": False,
    }


MORE: dict[str, dict[str, Any]] = {
    "messages": {
        "rank": {"bsonType": "int", "minimum": 1, "maximum": 4},
        "once": _text(1, 200),  # a second message with the same name is not added
        "news_id": ID,
        "reader_id": ID,
        "unclear_since": DATE,  # the first try of which nobody knows whether it arrived
        "reports": {
            "bsonType": "array",
            "maxItems": 3,
            "items": {"enum": ["delivery", "bounce", "spam"]},
        },
        "to_print": ID,  # a fingerprint of the address, so that a report about it can be checked
        "over_at": DATE,
        "state": {"enum": ["waiting", "sent", "failed", "unknown"]},
        "tries": {"bsonType": "int", "minimum": 0, "maximum": 1000},
    },
    "links": {"on_store": ID, "message_id": ID},
    "users": {"email_changed_at": DATE},
    "stores": {
        "stock_told": {
            "bsonType": "array",
            "maxItems": 100,
            "items": _exactly(
                {
                    "product_id": ID,
                    "level": {"enum": ["low", "sold_out"]},
                    "day": DATE,  # when it was told
                }
            ),
        },
        "news": {"enum": ["allowed", "stopped"]},
    },
}
LEFT = {"bsonType": ["int", "long"], "minimum": 0}
# What the mail service said last, and what the operator was warned about.
MAIL = {
    "hour_limit": LEFT, "hour_left": LEFT, "hour_until": DATE,
    "day_limit": LEFT, "day_left": LEFT, "day_until": DATE,
    "month_limit": LEFT, "month_left": LEFT, "month_until": DATE,
    "wait_until": DATE,
    "wrong_since": DATE,
    "warned_day": DATE,
    "warned_month": DATE,
}  # fmt: skip
NEW = {
    "mail_days": _exactly(
        {"_id": WORD, "day": DATE, "kind": WORD, "over_at": DATE},
        sent=WHOLE,
        arrived=WHOLE,
        bounced=WHOLE,
        spam=WHOLE,
        failed=WHOLE,
        unknown=WHOLE,
    ),
    "silent_addresses": _exactly(
        {
            "_id": ID,
            "reason": {"enum": ["no_mailbox", "blocked", "refused"]},
            "since": DATE,
            "over_at": DATE,
        },
        asked_again=DATE,  # its person says that it works. Then nothing is held back.
        account_id=ID,  # of that person, so that the operator knows whom it is about
    ),
    "mail_choices": _exactly(
        {
            "_id": ID,
            "store_id": ID,
            "user_id": ID,
            "orders": {"bsonType": "bool"},
            "stock": {"bsonType": "bool"},
            "week": {"bsonType": "bool"},
            "stop_key": KEY,
        }
    ),
    "readers": _exactly(
        {
            "_id": ID,
            "store_id": ID,
            "email": EMAIL,
            "state": {"enum": ["asked", "reads"]},
            "asked_at": DATE,
            "words": WORD,  # which text they agreed to, and in which language
            "stop_key": KEY,
        },
        agreed_at=DATE,
        over_at=DATE,  # only while they have not confirmed
    ),
    "newsletters": _exactly(
        {
            "_id": ID,
            "store_id": ID,
            "subject": _text(1, 120),
            "text": _text(1, 3000),
            "state": {"enum": ["draft", "sending", "sent", "stopped"]},
            "created_at": DATE,
            "updated_at": DATE,
        },
        to=WHOLE,
        arrived=WHOLE,
        spam=WHOLE,
        sent_at=DATE,
    ),
}


async def up(database: Database) -> None:
    for name, fields in MORE.items():
        validator = (await database[name].options())["validator"]
        rules = validator["$jsonSchema"]
        rules["properties"].update(fields)
        if name == "links":
            kinds = [*rules["properties"]["kind"]["enum"], "delete_store"]
            rules["properties"]["kind"] = {"enum": list(dict.fromkeys(kinds))}
        elif name == "messages" and {"required": ["over_at", "rank"]} not in rules["anyOf"]:
            rules["anyOf"].append({"required": ["over_at", "rank"]})  # after it was sent
        await database.command("collMod", name, validator=validator)

    server = (await database["server"].options())["validator"]
    fields = server["$jsonSchema"]["properties"]
    fields["_id"] = {"enum": list(dict.fromkeys([*fields["_id"]["enum"], "mail"]))}
    fields.update(MAIL)
    await database.command("collMod", "server", validator=server)

    there = await database.list_collection_names()
    for name, schema in NEW.items():
        if name in there:
            await database.command("collMod", name, validator={"$jsonSchema": schema})
        else:
            await database.create_collection(name, validator={"$jsonSchema": schema})

    # Messages from before: the second rank, and gone as soon as they would have been.
    three_days = timedelta(days=3).total_seconds() * 1000
    await database["messages"].update_many(
        {"rank": {"$exists": False}},
        [{"$set": {"rank": 2, "over_at": {"$add": ["$created_at", three_days]}}}],
    )
    messages = database["messages"]
    # Each has its own end now. This one is only for what the version before would leave behind.
    await database.command(
        "collMod",
        "messages",
        index={"name": "created_at_1", "expireAfterSeconds": 45 * 24 * 60 * 60},
    )
    await messages.create_index("over_at", expireAfterSeconds=0)
    await messages.create_index([("state", 1), ("rank", 1), ("next_at", 1)])
    await messages.create_index(
        "once", name="only_once", unique=True, partialFilterExpression={"once": {"$exists": True}}
    )
    for name in ("mail_days", "silent_addresses", "readers"):
        await database[name].create_index("over_at", expireAfterSeconds=0)
    await database["mail_days"].create_index("day")
    await database["mail_choices"].create_index([("store_id", 1), ("user_id", 1)], unique=True)
    await database["mail_choices"].create_index("stop_key", unique=True)
    await database["mail_choices"].create_index("user_id")
    await database["readers"].create_index([("store_id", 1), ("email", 1)], unique=True)
    await database["readers"].create_index("stop_key", unique=True)
    await database["newsletters"].create_index([("store_id", 1), ("created_at", -1)])
