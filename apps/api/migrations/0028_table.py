"""The owner's own number of a product, for bringing in a table again (006, FR-516)."""

from store_builder.core.database import Database


async def up(database: Database) -> None:
    validator = (await database["products"].options())["validator"]
    number = {"bsonType": "string", "minLength": 1, "maxLength": 40}
    validator["$jsonSchema"]["properties"]["item_number"] = number
    await database.command("collMod", "products", validator=validator)
