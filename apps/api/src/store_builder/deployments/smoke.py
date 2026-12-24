"""Opens a built store as a shopper would, before and after it goes live (FR-034)."""

import asyncio
import json
from collections.abc import Sequence
from html import unescape

from store_builder.deployments.base import Publisher, PublishUnavailable

ATTEMPTS = 5  # the first visit wakes the store up, and a moved address needs a moment
STAMP = "store-version.json"  # says which store and version this is


class SmokeFailed(Exception):
    """A page is missing or wrong. The text says which, for the log."""


def stamp(public_id: str, version_id: str) -> bytes:
    return json.dumps({"store": public_id, "version": version_id}).encode()


async def smoke_test(
    publisher: Publisher,
    address: str,
    expected_stamp: bytes,
    brand: str,
    products: Sequence[tuple[str, str]],  # address and name of each
    pause: float,
) -> None:
    """Raises SmokeFailed unless the right version of the right store works."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return await _look(publisher, address, expected_stamp, brand, products)
        except (SmokeFailed, PublishUnavailable) as problem:
            if attempt == ATTEMPTS:
                raise SmokeFailed(str(problem)) from problem
        await asyncio.sleep(pause)


async def _look(
    publisher: Publisher,
    address: str,
    expected_stamp: bytes,
    brand: str,
    products: Sequence[tuple[str, str]],
) -> None:
    async def page(path: str) -> str:
        status, text = await publisher.visit(address, path)
        if status != 200:
            raise SmokeFailed(f"{path} answered {status}")
        return unescape(text)

    try:
        found = json.loads(await page(f"/{STAMP}"))
    except ValueError:
        found = None
    if found != json.loads(expected_stamp):
        raise SmokeFailed("another store or version answered")
    if brand not in await page("/"):
        raise SmokeFailed("the home page does not show the brand")
    listed = await page("/products")
    if not any(name in listed for _, name in products):
        raise SmokeFailed("the product list shows no product")
    slug, name = products[0]
    if name not in await page(f"/products/{slug}"):
        raise SmokeFailed("the product page does not show its product")
