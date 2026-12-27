"""Two things that a browser test cannot do itself. It refuses every database not for tests.

From apps/api: uv run python -m tests.allow_real_orders [time]
Without a word, the newest store gets the operator's yes. The real way needs approved terms, and
another browser test checks that it refuses without them. With "time", the time to pay is over for
every unpaid order.
"""

import asyncio
import sys
from datetime import UTC, datetime

from store_builder.core.config import Settings
from store_builder.core.database import connect


async def main(what: str) -> None:
    settings = Settings()
    if settings.app_env != "test" or not settings.mongodb_database.endswith("_test"):
        raise SystemExit("This is only for the test database.")
    client = connect(settings.mongodb_uri.get_secret_value())
    database, now = client[settings.mongodb_database], datetime.now(UTC)
    try:
        if what == "time":
            await database["orders"].update_many({"step": "to_pay"}, {"$set": {"pay_until": now}})
            return
        newest = await database["stores"].find().sort("created_at", -1).limit(1).to_list()
        if not newest:
            raise SystemExit("There is no store.")
        real = {"real": {"state": "given", "decided_at": now}}
        await database["stores"].update_one({"_id": newest[0]["_id"]}, {"$set": real})
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main("".join(sys.argv[1:2])))
