"""Gives the newest store of the test database the operator's yes, for browser tests only.

The real way needs approved terms, and another browser test checks that it refuses without them.
Run from apps/api: uv run python -m tests.allow_real_orders
"""

import asyncio
from datetime import UTC, datetime

from store_builder.core.config import Settings
from store_builder.core.database import connect


async def main() -> None:
    settings = Settings()
    if settings.app_env != "test" or not settings.mongodb_database.endswith("_test"):
        raise SystemExit("This is only for the test database.")
    client = connect(settings.mongodb_uri.get_secret_value())
    try:
        real = {"state": "given", "decided_at": datetime.now(UTC)}
        stores = client[settings.mongodb_database]["stores"]
        newest = await stores.find().sort("created_at", -1).limit(1).to_list()
        if not newest:
            raise SystemExit("There is no store.")
        await stores.update_one({"_id": newest[0]["_id"]}, {"$set": {"real": real}})
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
