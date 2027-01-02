"""Tests use a real local MongoDB. Start it with: docker compose -f infra/compose.yaml up -d"""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from migrations.run import migrate
from store_builder.app import create_app
from store_builder.core.config import Settings
from store_builder.core.database import Database, connect, open_checkpoints
from store_builder.trust.rules import first_records
from tests.shop import NAME, Shop

HOST = "127.0.0.1:27018/?directConnection=true"
APP_URI = os.environ.get("TEST_MONGODB_URI", f"mongodb://sb_app:local-only@{HOST}")
ADMIN_URI = os.environ.get("TEST_MONGODB_ADMIN_URI", f"mongodb://sb_migrate:local-only@{HOST}")
ORIGIN = "http://workspace.test"


class RealProvider(RuntimeError):
    """A test tried to reach the hosting provider, where servers cost real money (NFR-904)."""


# Servers cost real money, photos and pictures use up a real daily amount, and emails reach people.
REAL = ("hostinger.com", "cloudflare.com", "lettr.com")


def _never_the_real_provider(transport: Any, name: str) -> None:
    real = getattr(transport, name)

    def guarded(self: Any, request: httpx.Request) -> Any:
        host = request.url.host
        if any(host == one or host.endswith(f".{one}") for one in REAL):
            raise RealProvider(request.url.host)
        return real(self, request)

    setattr(transport, name, guarded)


# For every test, from the beginning. Invented answers use another transport.
_never_the_real_provider(httpx.HTTPTransport, "handle_request")
_never_the_real_provider(httpx.AsyncHTTPTransport, "handle_async_request")


@pytest.fixture(scope="session", autouse=True)
def structure() -> None:
    async def prepare() -> None:
        client = connect(ADMIN_URI)
        await client.drop_database(NAME)
        await migrate(client[NAME])
        await client.close()

    asyncio.run(prepare())


@pytest.fixture
async def admin_db() -> AsyncIterator[Database]:
    client = connect(ADMIN_URI)
    yield client[NAME]
    await client.close()


@pytest.fixture
async def app_db() -> AsyncIterator[Database]:
    client = connect(APP_URI)
    yield client[NAME]
    await client.close()


@pytest.fixture(autouse=True)
async def empty(admin_db: Database) -> None:
    for name in await admin_db.list_collection_names():
        if name != "migrations":
            await admin_db[name].delete_many({})
    await admin_db["rules"].insert_many(first_records(datetime.now(UTC)))


@pytest.fixture
def app() -> FastAPI:
    return create_app(
        Settings(
            _env_file=None,  # a developer's own settings must not change the results
            app_env="test",
            mongodb_uri=APP_URI,
            mongodb_database=NAME,
            workspace_origin=ORIGIN,
            owner_limits="off",  # one owner makes many stores in most tests
        )
    )


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, headers={"Origin": ORIGIN}) as test_client:
        yield test_client


@pytest.fixture
def checkpoints() -> Iterator[Any]:
    with open_checkpoints(APP_URI, NAME) as opened:
        yield opened


@pytest.fixture
def shop(app: FastAPI, client: TestClient, checkpoints: Any) -> Shop:
    shop = Shop(app, client, checkpoints, "owner@example.com")
    shop.submit()
    return shop


@pytest.fixture(scope="session")
def storefront_files() -> dict[str, str]:
    """The shared storefront as it is on this computer, with text files only."""
    root = Path(__file__).resolve().parents[3] / "storefront"
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in (root / "src").rglob("*")
        if path.is_file()
    }
