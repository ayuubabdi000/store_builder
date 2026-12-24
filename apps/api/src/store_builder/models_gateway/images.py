"""The interface every image model adapter follows, and its adapters.

Adapters make one attempt and never retry, because the caller counts attempts. What they return
is an unchecked file: images/files.py decides whether it can be used.
"""

import asyncio
import base64
import hashlib
import io
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageDraw, ImageFilter

from store_builder.core.config import Settings
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.stand_in import NAME as STAND_IN


@dataclass(frozen=True)
class ImageLimits:
    timeout_seconds: float = 145.0  # Modal gives up after 150
    most_bytes: int = 20 * 1024 * 1024


LIMITS = ImageLimits()


class ImageModel(Protocol):
    @property
    def name(self) -> str: ...

    async def create(
        self, job_id: str, prompt: str, width: int, height: int, seed: int, limits: ImageLimits
    ) -> bytes: ...

    async def edit(
        self, job_id: str, image: bytes, instruction: str, seed: int, limits: ImageLimits
    ) -> bytes:
        """Returns a changed picture of the same size."""
        ...


class RemoteImageModel:
    """Calls the image model that the project owner runs on Modal."""

    name = "modal"

    def __init__(
        self, url: str, token: str, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        address = urlsplit(url)
        local = address.hostname in ("localhost", "127.0.0.1")
        if not address.hostname or not (address.scheme == "https" or local):
            raise ValueError("IMAGE_MODEL_URL must start with https://")
        if not token:
            raise ValueError("IMAGE_MODEL_TOKEN is missing")
        self._url = url.rstrip("/")
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            transport=transport,
            follow_redirects=False,  # the token must not follow to another address
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def create(
        self, job_id: str, prompt: str, width: int, height: int, seed: int, limits: ImageLimits
    ) -> bytes:
        body = {"job_id": job_id, "prompt": prompt, "width": width, "height": height, "seed": seed}
        return await self._send("/create", body, limits)

    async def edit(
        self, job_id: str, image: bytes, instruction: str, seed: int, limits: ImageLimits
    ) -> bytes:
        body = {
            "job_id": job_id,
            "image": base64.b64encode(image).decode(),
            "instruction": instruction,
            "seed": seed,
        }
        return await self._send("/edit", body, limits)

    async def _send(self, path: str, body: dict[str, Any], limits: ImageLimits) -> bytes:
        """The answer is the picture's file itself."""
        data = bytearray()
        try:
            async with (
                asyncio.timeout(limits.timeout_seconds),
                self._client.stream(
                    "POST", self._url + path, json=body, timeout=limits.timeout_seconds
                ) as response,
            ):
                status = response.status_code
                if status in (401, 403):
                    raise ModelRefused("model_access")
                if status in (400, 413, 422):
                    raise ModelRefused("model_refused")
                if status != 200:
                    raise ModelUnavailable(f"status {status}")
                if not response.headers.get("content-type", "").startswith("image/"):
                    raise ModelUnavailable("the service sent an unknown answer")
                async for part in response.aiter_bytes():
                    data += part
                    if len(data) > limits.most_bytes:
                        raise ModelUnavailable("the service sent too much")
        except (httpx.HTTPError, TimeoutError) as exc:
            raise ModelUnavailable(type(exc).__name__) from exc
        return bytes(data)


class StandInImageModel:
    """Draws soft shapes without any AI, so that pictures can be tried before a model is connected.

    Asking for "offline" or "blank" shows what those problems look like.
    """

    name = STAND_IN

    async def create(
        self, job_id: str, prompt: str, width: int, height: int, seed: int, limits: ImageLimits
    ) -> bytes:
        return await self._draw(prompt, width, height, seed)

    async def edit(
        self, job_id: str, image: bytes, instruction: str, seed: int, limits: ImageLimits
    ) -> bytes:
        with Image.open(io.BytesIO(image)) as old:
            before = old.convert("RGB")
        return await self._draw(instruction, before.width, before.height, seed, before)

    async def _draw(
        self, words: str, width: int, height: int, seed: int, before: Image.Image | None = None
    ) -> bytes:
        asked = words.casefold()
        if "offline" in asked:
            raise ModelUnavailable("offline")
        if "blank" in asked:
            return _png(Image.new("RGB", (width, height), "white"))
        key = hashlib.sha256(f"{seed}/{words}".encode()).digest()
        return await asyncio.to_thread(_shapes, key, width, height, before)


def _shapes(key: bytes, width: int, height: int, before: Image.Image | None) -> bytes:
    def color(index: int, light: int) -> str:
        return f"hsl({key[index] * 360 // 256}, 55%, {light}%)"

    picture = Image.new("RGB", (width, height), color(0, 86))
    draw = ImageDraw.Draw(picture)
    size = min(width, height)
    for number in range(4):
        x, y = key[4 + number] * width // 256, key[8 + number] * height // 256
        radius = size // 6 + key[12 + number] * size // 1024
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), color(number, 62))
    picture = picture.filter(ImageFilter.GaussianBlur(size // 90))
    if before is not None:
        picture = Image.blend(before, picture, 0.45)
    return _png(picture)


def _png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


@asynccontextmanager
async def open_image_model(settings: Settings) -> AsyncIterator[ImageModel | None]:
    """None if pictures are turned off. Everything else works without them (FR-043)."""
    if settings.image_model_provider == "off":
        yield None
        return
    if settings.image_model_provider == "stand_in":
        yield StandInImageModel()
        return
    model = RemoteImageModel(
        settings.image_model_url, settings.image_model_token.get_secret_value()
    )
    try:
        yield model
    finally:
        await model.close()
