"""Lets a store be opened at its own web address (006, FR-520, FR-521).

Right at the door, an own address is translated into the one that the store has had from the
beginning. Everything behind it, such as the cart, orders, and private pages, works the same at
both. Pages of the old address lead to the new one, but never in the middle of buying.
"""

import re
import time
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any
from urllib.parse import urlsplit

from store_builder.core.config import Settings
from store_builder.core.database import HostedData
from store_builder.deployments.visitors import is_page

Scope = MutableMapping[str, Any]
App = Callable[[Scope, Any, Any], Awaitable[None]]
REMEMBERED = 10.0  # seconds
MOST = 1_000  # addresses that are remembered
# Private pages, the cart, and ordering stay where they were opened.
STAYS = re.compile(r"/(?:-/|shop-api/|cart|checkout|images/|_next/|_health)")


class OwnAddresses:
    def __init__(self, app: App, settings: Settings, hosted: Callable[[], HostedData]) -> None:
        shops = urlsplit(settings.shops_origin)
        self._app, self._hosted = app, hosted
        self._scheme, self._base = shops.scheme, shops.netloc
        self._on = settings.own_addresses == "on"
        self._known: dict[str, tuple[float, tuple[str, str] | None]] = {}

    async def _find(self, key: str, find: Callable[[], Awaitable[Any]]) -> Any:
        now = time.monotonic()
        if (known := self._known.get(key)) and now - known[0] < REMEMBERED:
            return known[1]
        found = await find()
        if len(self._known) >= MOST:
            self._known.clear()
        self._known[key] = (now, found)
        return found

    async def __call__(self, scope: Scope, receive: Any, send: Any) -> None:
        if not self._on or scope["type"] != "http":
            return await self._app(scope, receive, send)
        headers = {name: value.decode("latin-1") for name, value in reversed(scope["headers"])}
        host = headers.get(b"host", "").lower()
        plain = {name.decode("latin-1"): value for name, value in headers.items()}
        reads = scope["method"] in ("GET", "HEAD")
        if host.endswith(f".{self._base}"):
            name = host.removesuffix(f".{self._base}")
            # A cart at the old address would be empty at the new one.
            leads = reads and not STAYS.match(scope["path"]) and "__Host-cart=" not in plain.get(
                "cookie", ""
            )  # fmt: skip
            # Only a browser says this. Our own tests of a store look at exactly this address.
            if leads and plain.get("sec-fetch-dest") == "document" and is_page(plain):
                own = await self._find(host, lambda: self._hosted().own_address(name))
                if own:
                    return await self._lead(scope, send, own)
            return await self._app(scope, receive, send)
        found = await self._find(host, lambda: self._hosted().store_at(host))
        if found is None:
            return await self._app(scope, receive, send)
        address, name = found
        if host != address and reads:  # with "www.", or without it
            return await self._lead(scope, send, address)
        inside = f"{name}.{self._base}".encode()
        origin = f"{self._scheme}://{host}".encode()
        same = f"{self._scheme}://".encode() + inside
        changed = [
            (key, inside) if key == b"host"
            else (key, same) if key == b"origin" and value == origin
            else (key, value)
            for key, value in scope["headers"]
        ]  # fmt: skip
        await self._app({**scope, "headers": changed}, receive, send)

    async def _lead(self, scope: Scope, send: Any, address: str) -> None:
        """For now only. An owner may disconnect the address again."""
        place = scope.get("raw_path", scope["path"].encode()).partition(b"?")[0]
        if scope.get("query_string"):
            place += b"?" + scope["query_string"]
        headers = [
            (b"location", f"{self._scheme}://{address}".encode() + place),
            (b"cache-control", b"no-store"),
            (b"content-length", b"0"),
        ]
        await send({"type": "http.response.start", "status": 302, "headers": headers})
        await send({"type": "http.response.body", "body": b""})
