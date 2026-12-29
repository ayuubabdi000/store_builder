"""Calls any text model service that uses OpenAI's request format, as many services do."""

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field, ValidationError

from store_builder.models_gateway.coding import (
    ModelRefused,
    ModelReply,
    ModelRequest,
    ModelUnavailable,
)

logger = logging.getLogger(__name__)
# Some models think before they answer, and services count that as part of the answer.
ROOM_TO_THINK = 4_000
# Waiting is part of a request's time limit, so most of that limit must be left for the answer.
LONGEST_PAUSE = 60.0
# Answers arrive piece by piece. A long answer is fine, but a silent service is stuck.
LONGEST_SILENCE = 90.0
MOST_TEXT = 200_000
USED_UP = ("daily_quota_exceeded", "insufficient_quota")


# Services differ: the exact schema, or only "some JSON". The answers are checked by us anyway.
FORMS: tuple[Callable[[ModelRequest], dict[str, Any]], ...] = (
    lambda request: {
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": request.role, "schema": request.output_schema},
        }
    },
    lambda _: {"response_format": {"type": "json_object"}},
)


class _Message(BaseModel):
    content: str | None = Field(None, max_length=MOST_TEXT)


class _Choice(BaseModel):
    message: _Message


class _Usage(BaseModel):
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)


class _Answer(BaseModel):
    choices: list[_Choice] = Field(min_length=1)
    usage: _Usage | None = None


class _Piece(BaseModel):
    class Choice(BaseModel):
        delta: _Message = Field(default_factory=lambda: _Message(content=None))
        finish_reason: str | None = None

    choices: list[Choice] = []
    usage: _Usage | None = None
    error: object = None


class CompatibleCodingModel:
    name = "compatible"

    def __init__(
        self,
        url: str,
        token: str,
        model: str,
        per_minute: int = 0,  # requests that the service allows. No limit if 0.
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        send_format: bool = False,
    ) -> None:
        address = urlsplit(url)
        local = address.hostname in ("localhost", "127.0.0.1")
        if not address.hostname or not (address.scheme == "https" or local):
            raise ValueError("CODING_MODEL_URL must start with https://")
        if not token:
            raise ValueError("CODING_MODEL_TOKEN is missing")
        if not model:
            raise ValueError("CODING_MODEL_NAME is missing")
        self._url = url.rstrip("/") + "/chat/completions"
        self._model = model
        self._form = 0 if send_format else len(FORMS)  # the next one of FORMS to ask for
        self._gap = 60 / per_minute if per_minute else 0.0
        self._clock, self._sleep = clock, sleep
        self._next = clock()  # when the next request may start
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            transport=transport,
            follow_redirects=False,  # the token must not follow to another address
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def generate(self, request: ModelRequest) -> ModelReply:
        """Asks for the exact form of the answer, unless the service has refused that before."""
        first = self._form
        while request.send_format and self._form < len(FORMS):
            asked = self._form
            try:
                return await self._send(request, FORMS[asked](request))
            except _BadRequest as bad:
                logger.info("answer format refused", extra={"reason": bad.reason})
                self._form = max(self._form, asked + 1)
        try:
            return await self._send(request, {})
        except _BadRequest as bad:
            self._form = first  # it was not the format
            raise ModelRefused("model_refused") from bad

    async def _send(self, request: ModelRequest, form: dict[str, Any]) -> ModelReply:
        await self._wait_for_turn()
        body = {
            "model": self._model,
            "messages": request.messages,
            "max_tokens": request.max_tokens + ROOM_TO_THINK,
            "temperature": 0.3,
            "stream": True,
            "stream_options": {"include_usage": True},
            **form,
        }
        try:
            limits = httpx.Timeout(
                request.timeout_seconds, read=min(request.timeout_seconds, LONGEST_SILENCE)
            )
            async with self._client.stream(
                "POST", self._url, json=body, timeout=limits
            ) as response:
                if response.status_code != 200:
                    await response.aread()
                    raise self._problem(response)
                text, usage = await _read(response, self._clock)
        except (httpx.ReadTimeout, _Silent, asyncio.CancelledError) as exc:
            # Leaving early is noticed: services may refuse the next requests for a while.
            self._next = max(self._next, self._clock() + LONGEST_PAUSE)
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise ModelUnavailable("the service went silent") from exc
        except httpx.HTTPError as exc:
            raise ModelUnavailable(type(exc).__name__) from exc
        except ValidationError as exc:
            raise ModelUnavailable("the service sent an unknown answer") from exc
        if usage:
            return ModelReply(text, usage.prompt_tokens, usage.completion_tokens)
        # Without numbers from the service: about four characters to a token.
        asked = sum(len(message["content"]) for message in request.messages)
        return ModelReply(text, asked // 4 + 1, len(text) // 4)

    async def _wait_for_turn(self) -> None:
        now = self._clock()
        start = max(now, self._next)
        self._next = start + self._gap  # taken before waiting, so that two never share a turn
        if start > now:
            await self._sleep(start - now)

    def _problem(self, response: httpx.Response) -> Exception:
        status, code = response.status_code, _error_code(response)
        reason = f"status {status} {code}".strip()
        if status in (401, 402, 403, 404) or code in USED_UP:
            logger.warning("model refused", extra={"reason": reason})
            return ModelRefused("model_access")
        if status in (400, 413, 422):
            logger.warning("model refused", extra={"reason": reason})
            return _BadRequest(reason)
        asked = response.headers.get("retry-after", "")
        if re.fullmatch(r"[0-9]{1,9}", asked):
            pause = min(float(asked), LONGEST_PAUSE)
            self._next = max(self._next, self._clock() + pause)
        return ModelUnavailable(reason)


class _BadRequest(Exception):
    """The service understood us, and does not accept the request as it is."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class _Silent(Exception):
    """The connection is open, but no part of the answer arrives."""


async def _read(response: httpx.Response, clock: Callable[[], float]) -> tuple[str, _Usage | None]:
    if "text/event-stream" not in response.headers.get("content-type", ""):
        # Some services send everything at once, whatever they are asked.
        answer = _Answer.model_validate_json(await response.aread())
        return answer.choices[0].message.content or "", answer.usage
    parts: list[str] = []
    size, usage, complete = 0, None, False
    heard = clock()
    async for line in response.aiter_lines():
        if not line.startswith("data:"):
            # Lines that only keep the connection open are no answer.
            if clock() - heard > LONGEST_SILENCE:
                raise _Silent
            continue
        heard = clock()
        data = line.removeprefix("data:").strip()
        if data == "[DONE]":
            complete = True
            break
        piece = _Piece.model_validate_json(data)
        if piece.error:
            code = _short(piece.error.get("code")) if isinstance(piece.error, dict) else ""
            raise ModelUnavailable(
                f"the service stopped in the middle of its answer {code}".strip()
            )
        usage = piece.usage or usage
        for choice in piece.choices[:1]:
            parts.append(choice.delta.content or "")
            size += len(parts[-1])
            complete = complete or choice.finish_reason is not None
        if size > MOST_TEXT:
            raise ModelUnavailable("the answer was too long")
    if not complete:
        raise ModelUnavailable("the answer was cut off")
    return "".join(parts), usage


def _error_code(response: httpx.Response) -> str:
    """The short name of a problem. The rest of the message may repeat the owner's text."""
    try:
        return _short(response.json()["error"]["code"])
    except (ValueError, KeyError, TypeError):
        return ""


def _short(code: object) -> str:
    return code if isinstance(code, str) and re.fullmatch(r"[a-z0-9_]{1,60}", code) else ""
