"""Messages about the steps of an order, and reports about one order (005, FR-425, FR-426).

It only adds to the rules that are there. Every older record stays valid.
"""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
STEP = {
    "enum": ["to_pay", "to_check", "to_deliver", "on_the_way", "ready", "delivered", "canceled"]
}
ADDED: dict[str, dict[str, Any]] = {
    # Names the order, and neither the shopper's address nor the private link.
    "messages": {"order_id": ID, "on_store": ID, "step": STEP},
    "reports": {"order_number": {"bsonType": "int", "minimum": 1}},
}


async def up(database: Database) -> None:
    for name, fields in ADDED.items():
        validator = (await database[name].options())["validator"]
        rules = validator["$jsonSchema"]
        rules["properties"].update(fields)
        if name == "messages":
            rules["required"] = [one for one in rules["required"] if one != "email"]
            rules["anyOf"] = [{"required": ["email"]}, {"required": ["order_id", "on_store"]}]
        await database.command("collMod", name, validator=validator)
