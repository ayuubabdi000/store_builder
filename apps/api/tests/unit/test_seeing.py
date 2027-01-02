"""The AI that looks at photos, at Cloudflare. All answers are recorded shapes (012, FR-1116)."""

import base64
import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from store_builder.core.config import Settings
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.seeing import (
    CloudflareSeeingModel,
    StandInSeeingModel,
    open_seeing_model,
)
from tests.conftest import RealProvider

ACCOUNT = "0123456789abcdef" * 2


def model(answer: Any, seen: list[httpx.Request] | None = None) -> CloudflareSeeingModel:
    def handle(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        if isinstance(answer, Exception):
            raise answer
        assert isinstance(answer, httpx.Response)
        return answer

    return CloudflareSeeingModel(ACCOUNT, "secret-token", httpx.MockTransport(handle))


def good(text: Any = "{}", **more: Any) -> httpx.Response:
    message = {"choices": [{"message": {"role": "assistant", "content": text}}]}
    return httpx.Response(200, json={**message, **more})


async def test_the_photo_and_nothing_about_the_owner_is_sent() -> None:
    seen: list[httpx.Request] = []
    usage = {"prompt_tokens": 900, "completion_tokens": 70}
    reply = await model(good('{"clear": true}', usage=usage), seen).look(
        "Look.", b"photo", {"categories": ["Bags"]}
    )
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ('{"clear": true}', 900, 70)
    [request] = seen
    assert request.url.host == "api.cloudflare.com" and ACCOUNT in request.url.path
    assert request.headers["authorization"] == "Bearer secret-token"
    body = json.loads(request.content)
    assert set(body) == {"model", "max_tokens", "temperature", "messages"}
    words, picture = body["messages"][1]["content"]
    assert json.loads(words["text"]) == {"categories": ["Bags"]}
    assert base64.b64decode(picture["image_url"]["url"].partition(",")[2]) == b"photo"


@pytest.mark.parametrize(
    ("status", "code", "says"),
    [
        (429, 3036, "model_used_up"),
        (401, 10000, "model_access"),
        (400, 10000, "model_access"),
        (404, 0, "model_access"),
        (400, 5, "model_refused"),
        (413, 0, "model_refused"),
    ],
)
async def test_asking_again_cannot_help(status: int, code: int, says: str) -> None:
    answer = httpx.Response(status, json={"errors": [{"code": code, "message": "private"}]})
    with pytest.raises(ModelRefused) as found:
        await model(answer).look("Look.", b"photo", {})
    assert found.value.code == says


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(500, text="oops"),
        httpx.Response(429, json={"errors": [{"code": 1}]}),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"choices": []}),
        good(["a list"]),
        httpx.Response(200, content=b"x" * 300_000),
        httpx.ConnectTimeout("slow"),
    ],
)
async def test_asking_again_can_help(answer: Any) -> None:
    with pytest.raises(ModelUnavailable) as found:
        await model(answer).look("Look.", b"photo", {})
    assert "secret-token" not in str(found.value)


async def test_an_empty_answer_is_an_answer() -> None:
    assert (await model(good(None)).look("Look.", b"photo", {})).text == ""


def settings(provider: Any) -> Settings:
    uri = SecretStr("mongodb://a:b@c/")
    return Settings(_env_file=None, mongodb_uri=uri, seeing_model_provider=provider)


async def test_what_is_used() -> None:
    async with open_seeing_model(settings("off")) as nobody:
        assert nobody is None
    assert Settings.model_fields["seeing_model_provider"].default == "off"
    async with open_seeing_model(settings("stand_in")) as one:
        assert isinstance(one, StandInSeeingModel)
    with pytest.raises(ValueError, match="IMAGE_MODEL_ACCOUNT"):
        async with open_seeing_model(settings("cloudflare")):
            pass


async def test_no_test_reaches_the_real_service() -> None:
    real = CloudflareSeeingModel(ACCOUNT, "secret-token")
    with pytest.raises(RealProvider):
        await real.look("Look.", b"photo", {})
    await real.close()
