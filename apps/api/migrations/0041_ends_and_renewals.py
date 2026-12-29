"""Ends that the operator sets, and servers that are renewed (010, FR-919, FR-921, FR-931).

It only adds, for the version before.
"""

from typing import Any

from store_builder.core.database import Database

NEW: dict[str, dict[str, Any]] = {
    # What was told after the end of a plan, and how many days nobody has paid for.
    "plan": {
        "late": {"bsonType": "array", "maxItems": 2, "items": {"enum": [7, 1]}},
        "unpaid": {"bsonType": ["int", "long"], "minimum": 0},
    },
    # The end of a server that is renewed, before the renewal.
    "order": {"ends_at": {"bsonType": "date"}},
}


async def up(database: Database) -> None:
    users = (await database["users"].options())["validator"]
    users["$jsonSchema"]["properties"]["plan"]["properties"].update(NEW["plan"])
    await database.command("collMod", "users", validator=users)
    orders = (await database["server_orders"].options())["validator"]
    orders["$jsonSchema"]["properties"].update(NEW["order"])
    await database.command("collMod", "server_orders", validator=orders)
