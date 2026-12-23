"""The only module that may use the MongoDB driver."""

from typing import Any

from pymongo import AsyncMongoClient

from store_builder.core.config import Settings

Client = AsyncMongoClient[dict[str, Any]]


def connect(settings: Settings) -> Client:
    return AsyncMongoClient(
        settings.mongodb_uri.get_secret_value(),
        serverSelectionTimeoutMS=5000,
        tz_aware=True,
        uuidRepresentation="standard",
    )


async def require_replica_set(client: Client) -> None:
    """Stop at startup if transactions are impossible, not when the first order is placed."""
    hello = await client.admin.command("hello")
    if not hello.get("setName"):
        raise RuntimeError("MongoDB must run as a replica set, because orders need transactions.")


async def is_ready(client: Client) -> bool:
    hello = await client.admin.command("hello")
    return bool(hello.get("isWritablePrimary"))
