"""How many AI failures an owner had in a month (GAP-018, FR-330 of specs/004).

It only adds to the rules that are there. Every older record stays valid.
"""

from store_builder.core.database import Database


async def up(database: Database) -> None:
    validator = (await database["usage"].options())["validator"]
    validator["$jsonSchema"]["properties"]["failures"] = {
        "bsonType": ["int", "long"],
        "minimum": 0,
    }
    await database.command("collMod", "usage", validator=validator)
