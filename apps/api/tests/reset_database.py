"""Empties the test database, so that the browser tests start without the stores of earlier runs.

It refuses every database that is not for tests. From apps/api: python -m tests.reset_database
"""

import asyncio

from store_builder.core.config import MigrationSettings
from store_builder.core.database import connect


async def main() -> None:
    settings = MigrationSettings()  # type: ignore[call-arg]  # values come from the environment
    if not settings.mongodb_database.endswith("_test"):
        raise SystemExit("This is not a test database, so nothing was deleted.")
    client = connect(settings.mongodb_admin_uri.get_secret_value())
    await client.drop_database(settings.mongodb_database)
    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
