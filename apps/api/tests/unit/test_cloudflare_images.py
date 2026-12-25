"""Pictures from Cloudflare's Workers AI, which has a free amount for each day."""

import base64
import io
from email import message_from_bytes
from email.message import Message
from typing import Any

import httpx
import pytest
from PIL import Image

from store_builder.core.config import Settings
from store_builder.images.files import check_generated
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.images import (
    LIMITS,
    CloudflareImageModel,
    ImageLimits,
    open_image_model,
)

ACCOUNT = "0123456789abcdef" * 2
SIZE = (1344, 768)


def picture(size: tuple[int, int] = SIZE) -> bytes:
    out = io.BytesIO()
    Image.linear_gradient("L").resize(size).convert("RGB").save(out, "PNG")
    return out.getvalue()


def good(image: str | None = None) -> httpx.Response:
    encoded = base64.b64encode(picture()).decode() if image is None else image
    return httpx.Response(200, json={"result": {"image": encoded}, "success": True, "errors": []})


def problem(status: int, code: int) -> httpx.Response:
    errors = [{"code": code, "message": "private words"}]
    return httpx.Response(status, json={"result": None, "success": False, "errors": errors})


def cloudflare(answer: Any, seen: list[httpx.Request] | None = None) -> CloudflareImageModel:
    def handle(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        result = answer(request) if callable(answer) else answer
        assert isinstance(result, httpx.Response)
        return result

    return CloudflareImageModel(ACCOUNT, "test-token", httpx.MockTransport(handle))


def fields(request: httpx.Request) -> dict[str, bytes]:
    kind = request.headers["content-type"]
    assert kind.startswith("multipart/form-data")
    message = message_from_bytes(f"Content-Type: {kind}\r\n\r\n".encode() + request.content)
    parts = message.get_payload()
    assert isinstance(parts, list)
    found = {}
    for part in parts:
        assert isinstance(part, Message)
        data = part.get_payload(decode=True)
        assert isinstance(data, bytes)
        found[str(part.get_param("name", header="content-disposition"))] = data
    return found


async def test_it_creates_and_changes_pictures() -> None:
    seen: list[httpx.Request] = []
    model = cloudflare(lambda _: good(), seen)
    made = await model.create("job-1", "A candle", *SIZE, 7, LIMITS)
    stored = check_generated(made, SIZE, LIMITS.most_bytes)
    await model.edit("job-1", stored, "Make it green", 8, LIMITS)
    create, edit = seen
    for request in seen:
        assert str(request.url) == (
            f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}"
            "/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
        )
        assert request.headers["authorization"] == "Bearer test-token"
    assert fields(create) == {
        "prompt": b"A candle",
        "width": b"1344",
        "height": b"768",
        "seed": b"7",
    }
    asked = fields(edit)
    with Image.open(io.BytesIO(asked.pop("input_image_0"))) as small:
        assert max(small.size) < 512  # the service's own limit
        assert small.width / small.height == pytest.approx(1344 / 768, abs=0.02)
    # The new picture has the size of the old one, not of the small copy.
    assert asked == {"prompt": b"Make it green", "width": b"1344", "height": b"768", "seed": b"8"}


def slow(_: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow")


@pytest.mark.parametrize(
    "answer",
    [
        slow,
        httpx.Response(500),
        problem(429, 3040),
        problem(408, 3007),
        httpx.Response(302, headers={"location": "https://elsewhere.test/"}),
        httpx.Response(200, text="<html>Hello</html>"),
        httpx.Response(200, json=["not", "this"]),
        httpx.Response(200, json={"result": {}, "success": True}),
        good("not base64!"),
        good("A" * 4000),
    ],
)
async def test_problems_that_may_pass(answer: Any) -> None:
    seen: list[httpx.Request] = []
    with pytest.raises(ModelUnavailable) as raised:
        await cloudflare(answer, seen).create("j", "p", *SIZE, 1, ImageLimits(most_bytes=1000))
    assert len(seen) == 1  # the caller counts attempts
    assert "private words" not in str(raised.value)


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (problem(429, 3036), "model_used_up"),
        (problem(401, 10000), "model_access"),
        (problem(403, 5035), "model_access"),
        (problem(404, 7003), "model_access"),
        (problem(400, 6003), "model_access"),  # a token that is not written like one
        (problem(400, 3030), "model_refused"),
        (problem(413, 3006), "model_refused"),
    ],
)
async def test_problems_that_will_not_pass(answer: httpx.Response, code: str) -> None:
    with pytest.raises(ModelRefused) as refused:
        await cloudflare(answer).create("j", "p", *SIZE, 1, LIMITS)
    assert refused.value.code == code


async def test_settings() -> None:
    for account, token in ((ACCOUNT, ""), ("", "t"), ("me@example.com", "t"), ("../x", "t")):
        with pytest.raises(ValueError, match="IMAGE_MODEL_") as wrong:
            CloudflareImageModel(account, token)
        assert not account or account not in str(wrong.value)
    settings = Settings(
        _env_file=None,
        mongodb_uri="mongodb://x",
        image_model_provider="cloudflare",
        image_model_account=ACCOUNT,
        image_model_token="t",
    )
    async with open_image_model(settings) as model:
        assert model is not None and model.name == "cloudflare"
