"""The interface every image model adapter follows, and its adapters.

Adapters make one attempt and never retry, because the caller counts attempts. What they return
is an unchecked file: images/files.py decides whether it can be used.
"""

import asyncio
import base64
import hashlib
import io
import json
import re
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
    timeout_seconds: float = 180.0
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


class KaggleImageModel:
    """Calls the image model that the project owner runs in a Kaggle notebook."""

    name = "kaggle"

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


class CloudflareImageModel:
    """Calls FLUX.2 klein 4B at Cloudflare's Workers AI, which has a free amount for each day.

    On Cloudflare's free plan, requests above that amount fail and are never charged.
    https://developers.cloudflare.com/workers-ai/platform/pricing/
    """

    name = "cloudflare"
    MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
    MOST_SIDE = 504  # a picture to change must be smaller than 512 x 512
    USED_UP = 3036
    # A wrong token or account can also come back as an ordinary bad request.
    NO_ACCESS = frozenset({6003, 7003, 9106, 9109, 10000})

    def __init__(
        self, account: str, token: str, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        if not re.fullmatch(r"[0-9a-f]{32}", account):
            raise ValueError(
                "IMAGE_MODEL_ACCOUNT must be your account ID, of 32 letters and digits"
            )
        if not token:
            raise ValueError("IMAGE_MODEL_TOKEN is missing")
        self._url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{self.MODEL}"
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
        return await self._send(prompt, width, height, seed, limits)

    async def edit(
        self, job_id: str, image: bytes, instruction: str, seed: int, limits: ImageLimits
    ) -> bytes:
        small, width, height = await asyncio.to_thread(_smaller, image, self.MOST_SIDE)
        return await self._send(instruction, width, height, seed, limits, small)

    async def _send(
        self,
        prompt: str,
        width: int,
        height: int,
        seed: int,
        limits: ImageLimits,
        image: bytes | None = None,
    ) -> bytes:
        texts = {"prompt": prompt, "width": str(width), "height": str(height), "seed": str(seed)}
        # The service wants a form with parts, even without a file.
        form: dict[str, Any] = {name: (None, text) for name, text in texts.items()}
        if image is not None:
            form["input_image_0"] = ("image.png", image, "image/png")
        most = limits.most_bytes * 4 // 3 + 10_000  # the picture comes as text, which is longer
        data = bytearray()
        try:
            async with (
                asyncio.timeout(limits.timeout_seconds),
                self._client.stream(
                    "POST", self._url, files=form, timeout=limits.timeout_seconds
                ) as response,
            ):
                async for part in response.aiter_bytes():
                    data += part
                    if len(data) > most:
                        raise ModelUnavailable("the service sent too much")
        except (httpx.HTTPError, TimeoutError) as exc:
            raise ModelUnavailable(type(exc).__name__) from exc
        return self._read(response.status_code, bytes(data), limits.most_bytes)

    def _read(self, status: int, data: bytes, most_bytes: int) -> bytes:
        try:
            answer = json.loads(data)
        except ValueError:
            answer = None
        answer = answer if isinstance(answer, dict) else {}
        if status != 200:
            errors = answer.get("errors")
            listed = errors if isinstance(errors, list) else []
            codes = {error.get("code") for error in listed if isinstance(error, dict)}
            if self.USED_UP in codes:
                raise ModelRefused("model_used_up")
            if status in (401, 403, 404, 410) or codes & self.NO_ACCESS:
                raise ModelRefused("model_access")
            if status in (400, 413, 422):
                raise ModelRefused("model_refused")
            raise ModelUnavailable(f"status {status}")
        result = answer.get("result")
        encoded = result.get("image") if isinstance(result, dict) else None
        if not isinstance(encoded, str) or not encoded:
            raise ModelUnavailable("the service sent an unknown answer")
        try:
            picture = base64.b64decode(encoded, validate=True)
        except ValueError as exc:
            raise ModelUnavailable("the service sent an unknown answer") from exc
        if len(picture) > most_bytes:
            raise ModelUnavailable("the service sent too much")
        return picture


def _smaller(image: bytes, most_side: int) -> tuple[bytes, int, int]:
    """A copy that fits the limit, and the width and height of the picture itself."""
    with Image.open(io.BytesIO(image)) as old:
        copy = old.convert("RGB")
    width, height = copy.size
    copy.thumbnail((most_side, most_side))
    return _png(copy), width, height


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
    token = settings.image_model_token.get_secret_value()
    model = (
        CloudflareImageModel(settings.image_model_account, token)
        if settings.image_model_provider == "cloudflare"
        else KaggleImageModel(settings.image_model_url, token)
    )
    try:
        yield model
    finally:
        await model.close()
