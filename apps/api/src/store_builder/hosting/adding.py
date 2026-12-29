"""Tests a new server with a real store page, before any store of an owner goes there (010, FR-916).

The store is our own storefront with one invented product. Nothing of an owner is sent.
"""

import asyncio
import base64
import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import Any
from uuid import UUID

from store_builder.commerce.storefront_routes import PublicProduct
from store_builder.commerce.versions import latest_commit, source
from store_builder.core.database import Record, ServerData
from store_builder.sandbox.checks import pack
from store_builder.sandbox.provider import (
    Look,
    RemoteSandbox,
    SandboxBroken,
    SandboxProvider,
    SandboxUnavailable,
)

logger = logging.getLogger(__name__)
PAUSE = 30.0  # seconds
LONGEST = 240.0  # seconds for building and opening the page
LEAST = 0.9  # of the memory that was bought. The system itself keeps a little.
STORE = "store-builder-test"
NAME = "Invented test product"
PRODUCT = PublicProduct.model_validate(
    {
        "id": UUID(int=1),
        "slug": "test",
        "name": NAME,
        "description": "Only for testing a server.",
        "price_minor": 1_000,
        "currency": "USD",
        "category": "Test",
        "image": {"kind": "placeholder", "ref": "test", "alt": NAME},
        "pictures": [],
        "attributes": [],
        "options": [],
        "variants": [],
        "availability": "available",
    }
).model_dump_json()
Way = Callable[[Mapping[str, Any]], RemoteSandbox | None]
Files = Callable[[], Awaitable[Mapping[str, bytes]]]


class TestFailed(Exception):
    """The server answers, but a store would not work there."""

    __test__ = False  # for pytest, which would take it for a test


async def our_storefront() -> Mapping[str, bytes]:
    return await source(await latest_commit())


def _answer(path: Any) -> tuple[int, str]:
    here = f"/storefront/v1/stores/{STORE}"
    if path == f"{here}/products":
        return 200, f"[{PRODUCT}]"
    return (200, PRODUCT) if path == f"{here}/products/test" else (404, "{}")


async def try_page(
    sandboxes: SandboxProvider, files: Mapping[str, bytes], longest: float = LONGEST
) -> None:
    """Builds a store there, and opens a page that shows its product.

    Raises TestFailed if it does not work, and SandboxUnavailable if nothing was learned.
    """
    try:
        async with asyncio.timeout(longest), sandboxes.open("shop") as box:
            await box.send({"files": pack(files), "store": STORE})
            while (message := await box.receive()) is not None:
                if "catalog" in message:
                    status, body = _answer(message.get("path"))
                    content = base64.b64encode(body.encode()).decode()
                    about = {"catalog": message["catalog"], "status": status}
                    await box.send({**about, "type": "application/json", "body": content})
                elif message.get("ready"):
                    await box.send({"page": 1, "method": "GET", "path": "/products", "headers": {}})
                elif "page" in message:
                    return _read(message)
                elif problem := message.get("problem"):
                    said = f"{problem}: {str(message.get('output', ''))[-300:]}"
                    raise TestFailed(said)
        raise TestFailed("the store ended by itself")
    except TimeoutError as slow:
        raise TestFailed("the store took too long") from slow
    except SandboxBroken as problem:
        raise TestFailed(str(problem)) from problem


def _read(message: Mapping[str, Any]) -> None:
    try:
        text = base64.b64decode(message["body"]).decode()
    except (KeyError, TypeError, ValueError) as problem:
        raise TestFailed("the page cannot be read") from problem
    if message.get("status") != 200 or NAME not in text:
        raise TestFailed(f"the page answered {message.get('status')}, or without its product")


class Adder:
    """Takes each new server from `setting_up` through `testing` to `ready`, or to `broken`."""

    def __init__(self, servers: ServerData, way: Way, files: Files = our_storefront) -> None:
        self._servers, self._way, self._files = servers, way, files

    async def go_on(self) -> None:
        """One after the other. Safe to repeat, and to stop anywhere."""
        for server in await self._servers.new():
            about = {"server": str(server["_id"])}
            try:
                await self._try(server, about)
            except (SandboxUnavailable, TimeoutError) as problem:
                # Not there yet. Its script may still run, so it stays as it is.
                logger.info("a new server is not ready", extra={**about, "reason": str(problem)})
            except Exception:
                logger.exception("could not test a new server", extra=about)

    async def _try(self, server: Record, about: Record) -> None:
        way = self._way(server)
        if way is None:
            return
        look = await way.look()
        if problem := _too_small(server, look):
            await self._servers.move(server["_id"], "broken", trouble="size")
            logger.warning("a new server is too small", extra={**about, "reason": problem})
            return
        await self._servers.move(server["_id"], "testing", disk_mb=look.disk_mb, cpus=look.cpus)
        try:
            await try_page(way, await self._files())
        except TestFailed as problem:
            await self._servers.move(server["_id"], "broken", trouble="test")
            logger.warning("a new server failed", extra={**about, "reason": str(problem)})
        else:
            await self._servers.move(server["_id"], "ready")
            logger.info("a new server is ready", extra=about)


def _too_small(server: Record, look: Look) -> str | None:
    """Its places were worked out from the memory that was named when it was added."""
    if look.memory_mb >= LEAST * server["memory_mb"]:
        return None
    return f"{look.memory_mb} MB instead of {server['memory_mb']}"


async def keep_adding(adder: Adder, pause: float = PAUSE) -> None:
    """Runs until it is cancelled."""
    while True:
        try:
            await adder.go_on()
        except Exception:
            logger.exception("could not look for new servers")
        await asyncio.sleep(pause)
