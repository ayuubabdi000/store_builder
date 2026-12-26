"""Keeps deleted things deleted after a backup was restored (FR-311)."""

from store_builder.core.database import Database, LeavingData


async def clean_after_restore(database: Database) -> bool:
    """Runs before the other programs start. infra/server/backup.sh leaves the mark for it."""
    leaving = LeavingData(database)
    if not await leaving.was_restored():
        return False
    await leaving.clean_restored()
    return True
