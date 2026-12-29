"""Switches credits on for a browser test. It refuses every database that is not for tests.

From apps/api: uv run python -m tests.credits_on day | on 30 | price create_brand 4 | example | off
"day" only switches them on. "on" also gives the newest account a running plan with so many credits.
"price" changes one price at once. The operator's own pages for this come later
(T775 and T777 of 008).
"""

import asyncio
import sys
from datetime import UTC, datetime
from uuid import uuid4

from store_builder.core.config import Settings
from store_builder.core.database import connect
from store_builder.credits.prices import FIRST
from tests.crediting import give_plan, switch_on


async def main(what: str, *more: str) -> None:
    settings = Settings()
    if settings.app_env != "test" or not settings.mongodb_database.endswith("_test"):
        raise SystemExit("This is only for the test database.")
    client = connect(settings.mongodb_uri.get_secret_value())
    database, now = client[settings.mongodb_database], datetime.now(UTC)
    try:
        if what == "off":
            await database["settings"].update_one(
                {"_id": "owners"}, {"$unset": {"credits_from": 1, "example": 1}}
            )
        elif what == "price":
            prices = {**FIRST, more[0]: int(more[1])}
            await database["prices"].insert_one(
                {"_id": uuid4(), "begins": now, "created_at": now, "credits": prices}
            )
        elif what == "day":
            await switch_on(database)
        elif what == "example":  # the newest store, whoever owns it
            [store] = await database["stores"].find().sort("created_at", -1).limit(1).to_list()
            await switch_on(database)
            shown = {"$set": {"example": store["_id"]}}
            await database["settings"].update_one({"_id": "owners"}, shown)
        else:
            [newest] = await database["users"].find().sort("created_at", -1).limit(1).to_list()
            await give_plan(database, newest["_id"], int(more[0]))
            await switch_on(database)
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
