"""Downloads a supplier's photo from the marketplaces' own picture servers, and nowhere else."""

import asyncio
from urllib.parse import urlsplit

import httpx

HOST = ".alicdn.com"
MOST_PHOTO = 10 * 1024 * 1024
SECONDS = 30.0


class PhotoUnavailable(Exception):
    """The photo could not be downloaded."""


async def fetch_photo(address: str, transport: httpx.AsyncBaseTransport | None = None) -> bytes:
    parts = urlsplit(address)
    usual = parts.port in (None, 443) and not parts.username
    if parts.scheme != "https" or not (parts.hostname or "").endswith(HOST) or not usual:
        raise PhotoUnavailable("not an approved address")
    data = bytearray()
    try:
        async with (
            asyncio.timeout(SECONDS),
            # A redirect could lead anywhere, so none is followed.
            httpx.AsyncClient(transport=transport, follow_redirects=False) as client,
            client.stream("GET", address) as response,
        ):
            if response.status_code != 200:
                raise PhotoUnavailable(f"status {response.status_code}")
            async for part in response.aiter_bytes():
                data += part
                if len(data) > MOST_PHOTO:
                    raise PhotoUnavailable("too large")
    except (httpx.HTTPError, TimeoutError) as exc:
        raise PhotoUnavailable(type(exc).__name__) from exc
    return bytes(data)
