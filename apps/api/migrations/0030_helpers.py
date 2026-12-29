"""Helpers of a store, and who did what (006, FR-522 to FR-524). Older records stay valid."""

from typing import Any

from store_builder.core.database import Database

ID = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
BOOL = {"bsonType": "bool"}
BY = {
    "bsonType": "object",
    "required": ["user_id", "at"],
    "properties": {"user_id": ID, "at": DATE},
    "additionalProperties": False,
}
HELPERS = {
    "bsonType": "object",
    "required": ["_id", "store_id", "orders", "products", "state", "invited_at"],
    "properties": {
        "_id": ID,
        "store_id": ID,
        # Missing after the helper has deleted their own account.
        "email": {"bsonType": "string", "minLength": 3, "maxLength": 254},
        "user_id": ID,  # once they have joined
        "orders": BOOL,
        "products": BOOL,
        # A removed one stays, so that what they did still has a name.
        "state": {"enum": ["invited", "works", "removed"]},
        "token_hash": ID,
        "expires_at": DATE,
        "invited_at": DATE,
        "joined_at": DATE,
    },
    "additionalProperties": False,
}


async def _change(database: Database, name: str, fields: dict[str, Any]) -> None:
    validator = (await database[name].options())["validator"]
    validator["$jsonSchema"]["properties"].update(fields)
    await database.command("collMod", name, validator=validator)


async def up(database: Database) -> None:
    validator = {"$jsonSchema": HELPERS}
    if "helpers" in await database.list_collection_names():
        await database.command("collMod", "helpers", validator=validator)
    else:
        await database.create_collection("helpers", validator=validator)
    there = {"$exists": True}
    helpers = database["helpers"]
    await helpers.create_index(
        [("store_id", 1), ("email", 1)], unique=True, partialFilterExpression={"email": there}
    )
    await helpers.create_index(
        "token_hash", unique=True, partialFilterExpression={"token_hash": there}
    )
    await helpers.create_index("user_id", partialFilterExpression={"user_id": there})
    await _change(database, "products", {"changed": BY})
    await _change(database, "stock", {"changed": BY})
    # Somebody who came only to help. They need an own invitation for stores of their own.
    await _change(database, "users", {"helper_only": BOOL})
    orders = (await database["orders"].options())["validator"]
    step = orders["$jsonSchema"]["properties"]["steps"]["items"]
    step["properties"]["user_id"] = ID
    await database.command("collMod", "orders", validator=orders)
