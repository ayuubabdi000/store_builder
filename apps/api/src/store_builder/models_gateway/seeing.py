"""The interface of an AI that can look at a photo, and its adapters (012, FR-1116).

It is apart from the text service on purpose: owners' photos may only go to a service that does not
learn from them. Adapters make one attempt and never retry, because the caller counts attempts.
"""

import asyncio
import base64
import json
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Protocol

import httpx

from store_builder.core.config import Settings
from store_builder.models_gateway.coding import ModelRefused, ModelReply, ModelUnavailable
from store_builder.models_gateway.images import CloudflareImageModel
from store_builder.models_gateway.stand_in import NAME as STAND_IN

SECONDS = 60.0
MOST_WORDS = 3_000  # tokens. It thinks before it answers: 1,500 was too little for one of 8 photos.
MOST_ANSWER = 200_000  # bytes


class SeeingModel(Protocol):
    @property
    def name(self) -> str: ...

    async def look(self, instructions: str, photo: bytes, told: dict[str, Any]) -> ModelReply:
        """`photo` is a JPEG. `told` is what the AI may know besides."""
        ...


class CloudflareSeeingModel:
    """Gemma 4 at Cloudflare's Workers AI, which neither keeps nor learns from what it gets.

    https://developers.cloudflare.com/workers-ai/platform/data-usage/
    On the free plan, requests above the daily amount fail and are never charged. Making pictures
    uses the same amount.
    """

    name = "cloudflare"
    MODEL = "@cf/google/gemma-4-26b-a4b-it"

    def __init__(
        self, account: str, token: str, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        if not re.fullmatch(r"[0-9a-f]{32}", account):
            raise ValueError(
                "IMAGE_MODEL_ACCOUNT must be your account ID, of 32 letters and digits"
            )
        if not token:
            raise ValueError("IMAGE_MODEL_TOKEN is missing")
        root = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1"
        self._url = f"{root}/chat/completions"
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            transport=transport,
            follow_redirects=False,  # the token must not follow to another address
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def look(self, instructions: str, photo: bytes, told: dict[str, Any]) -> ModelReply:
        address = f"data:image/jpeg;base64,{base64.b64encode(photo).decode()}"
        body = {
            "model": self.MODEL,
            "max_tokens": MOST_WORDS,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": instructions},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": json.dumps(told, ensure_ascii=False)},
                        {"type": "image_url", "image_url": {"url": address}},
                    ],
                },
            ],
        }
        data = bytearray()
        try:
            async with (
                asyncio.timeout(SECONDS),
                self._client.stream("POST", self._url, json=body, timeout=SECONDS) as response,
            ):
                async for part in response.aiter_bytes():
                    data += part
                    if len(data) > MOST_ANSWER:
                        raise ModelUnavailable("the service sent too much")
        except (httpx.HTTPError, TimeoutError) as exc:
            raise ModelUnavailable(type(exc).__name__) from exc
        return _read(response.status_code, bytes(data))


def _read(status: int, data: bytes) -> ModelReply:
    try:
        answer = json.loads(data)
    except ValueError:
        answer = None
    answer = answer if isinstance(answer, dict) else {}
    if status != 200:
        errors = answer.get("errors")
        listed = errors if isinstance(errors, list) else []
        codes = {one.get("code") for one in listed if isinstance(one, dict)}
        if CloudflareImageModel.USED_UP in codes:
            raise ModelRefused("model_used_up")
        if status in (401, 403, 404, 410) or codes & CloudflareImageModel.NO_ACCESS:
            raise ModelRefused("model_access")
        if status in (400, 413, 422):
            raise ModelRefused("model_refused")
        raise ModelUnavailable(f"status {status}")
    try:
        text = answer["choices"][0]["message"]["content"] or ""
        used = answer.get("usage") or {}
        spent = int(used.get("prompt_tokens", 0)), int(used.get("completion_tokens", 0))
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ModelUnavailable("the service sent an unknown answer") from exc
    if not isinstance(text, str):
        raise ModelUnavailable("the service sent an unknown answer")
    return ModelReply(text, *spent)


class StandInSeeingModel:
    """Says nothing true about a photo, so that the pages can be tried without any AI."""

    name = STAND_IN
    KINDS = ("Dress", "Bag", "Scarf", "Lamp", "Bowl")

    async def look(self, instructions: str, photo: bytes, told: dict[str, Any]) -> ModelReply:
        kind = self.KINDS[sum(photo) % len(self.KINDS)]
        known = told.get("categories") or [f"{kind}s"]
        words = {
            "clear": True,
            "name": f"Example {kind.lower()}",
            "description": f"An example text for a {kind.lower()}. No AI has seen your photo.",
            "category": known[0],
        }
        return ModelReply(json.dumps(words), 0, 0)


@asynccontextmanager
async def open_seeing_model(settings: Settings) -> AsyncIterator[SeeingModel | None]:
    """None if it is turned off. Then owners type names and descriptions themselves."""
    if settings.seeing_model_provider == "off":
        yield None
        return
    if settings.seeing_model_provider == "stand_in":
        yield StandInSeeingModel()
        return
    token = settings.image_model_token.get_secret_value()
    model = CloudflareSeeingModel(settings.image_model_account, token)
    try:
        yield model
    finally:
        await model.close()
