"""What an order needs for help and returns (005, FR-444 to FR-447).

It only adds to the rules that are there. Every older record stays valid.
"""

from store_builder.core.database import Database


async def up(database: Database) -> None:
    validator = (await database["orders"].options())["validator"]
    fields = validator["$jsonSchema"]["properties"]
    # As the shopper read it before ordering. A later change of the store does not shorten it.
    fields["return_days"] = {"bsonType": "int", "minimum": 0, "maximum": 60}
    # All that was ever sent back, so that nothing goes back twice.
    fields["payment"]["properties"]["returned_minor"] = {
        "bsonType": ["int", "long"],
        "minimum": 0,
    }
    await database.command("collMod", "orders", validator=validator)
