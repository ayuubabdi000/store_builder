"""Records when a brief was submitted."""

from store_builder.core.database import Database


async def up(database: Database) -> None:
    info = await (await database.list_collections(filter={"name": "briefs"})).next()
    validator = info["options"]["validator"]
    validator["$jsonSchema"]["properties"]["submitted_at"] = {"bsonType": ["date", "null"]}
    await database.command("collMod", "briefs", validator=validator)
