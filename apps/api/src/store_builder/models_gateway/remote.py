"""Calls the coding model that the project owner runs on Modal (model-services/modal_app.py)."""

from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field, ValidationError

from store_builder.models_gateway.coding import (
    ModelRefused,
    ModelReply,
    ModelRequest,
    ModelUnavailable,
)


class _Answer(BaseModel):
    text: str = Field(max_length=200_000)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class RemoteCodingModel:
    name = "modal"

    def __init__(
        self, url: str, token: str, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        address = urlsplit(url)
        local = address.hostname in ("localhost", "127.0.0.1")
        if not address.hostname or not (address.scheme == "https" or local):
            raise ValueError("CODING_MODEL_URL must start with https://")
        if not token:
            raise ValueError("CODING_MODEL_TOKEN is missing")
        self._url = url.rstrip("/") + "/generate"
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            transport=transport,
            follow_redirects=False,  # the token must not follow to another address
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def generate(self, request: ModelRequest) -> ModelReply:
        body = {
            "job_id": request.job_id,
            "role": request.role,
            "messages": request.messages,
            "output_schema": request.output_schema,
            "max_tokens": request.max_tokens,
        }
        try:
            response = await self._client.post(
                self._url, json=body, timeout=request.timeout_seconds
            )
        except httpx.HTTPError as exc:
            raise ModelUnavailable(type(exc).__name__) from exc
        status = response.status_code
        if status in (401, 403):
            raise ModelRefused("model_access")
        if status in (400, 413, 422):
            raise ModelRefused("model_refused")
        if status != 200:
            raise ModelUnavailable(f"status {status}")
        try:
            answer = _Answer.model_validate_json(response.content)
        except ValidationError as exc:
            raise ModelUnavailable("the service sent an unknown answer") from exc
        return ModelReply(**answer.model_dump())
