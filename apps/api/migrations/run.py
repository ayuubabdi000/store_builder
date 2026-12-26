"""Applies new migrations in order. Run from apps/api: uv run python -m migrations.run"""

import asyncio
import importlib
from datetime import UTC, datetime
from pathlib import Path

from store_builder.accounts.purge import clean_after_restore
from store_builder.core.config import MigrationSettings
from store_builder.core.database import Database, connect, require_replica_set


async def migrate(database: Database) -> list[str]:
    done = {record["_id"] async for record in database["migrations"].find()}
    applied = []
    for path in sorted(Path(__file__).parent.glob("[0-9]*.py")):
        if path.stem in done:
            continue
        # Migrations must be safe to repeat: a stop before the next line runs one again.
        await importlib.import_module(f"migrations.{path.stem}").up(database)
        await database["migrations"].insert_one({"_id": path.stem, "applied_at": datetime.now(UTC)})
        applied.append(path.stem)
    return applied


async def main() -> None:
    settings = MigrationSettings()  # type: ignore[call-arg]  # values come from the environment
    client = connect(settings.mongodb_admin_uri.get_secret_value())
    try:
        await require_replica_set(client)
        applied = await migrate(client[settings.mongodb_database])
        # The other programs wait for this one, so nobody sees what was deleted before.
        if await clean_after_restore(client[settings.mongodb_database]):
            print("A backup was restored. What had been deleted is deleted again.")
        print("Applied: " + ", ".join(applied) if applied else "The database is up to date.")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
