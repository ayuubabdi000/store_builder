"""Less typing (009). It only adds, for the version before."""

from store_builder.core.database import Database


async def up(database: Database) -> None:
    validator = (await database["briefs"].options())["validator"]
    validator["$jsonSchema"]["properties"].update(
        # Missing in briefs from before, and then it is Somalia.
        country={"bsonType": "string", "minLength": 1, "maxLength": 60},
        # What the owner has changed in a plan, so that a new one by the AI keeps it.
        kept={"bsonType": "object"},
    )
    await database.command("collMod", "briefs", validator=validator)
