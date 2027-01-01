"""A product may show as many photos as its store can hold. It only allows more."""

from typing import Any

from store_builder.core.database import Database

MOST = 1_000  # the same as in images/storage.py


async def _allow(database: Database, name: str, field: str, most: int) -> None:
    validator: dict[str, Any] = (await database[name].options())["validator"]
    validator["$jsonSchema"]["properties"][field]["maxItems"] = most
    await database.command("collMod", name, validator=validator)


async def up(database: Database) -> None:
    await _allow(database, "products", "pictures", MOST)
    await _allow(database, "photo_drafts", "photos", MOST)
