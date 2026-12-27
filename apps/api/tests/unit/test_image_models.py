"""Every image model adapter follows one contract, and outside files are never trusted."""

import base64
import io
import json
from typing import Any

import httpx
import pytest
from PIL import Image
from pydantic import ValidationError

from store_builder.core.config import Settings
from store_builder.images.download import MOST_PHOTO, PhotoUnavailable, fetch_photo
from store_builder.images.files import MOST_STORED, BadPicture, check_generated, fit, to_webp
from store_builder.images.prompts import NO_TEXT, color_word, describe, instruct
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.images import (
    LIMITS,
    ImageLimits,
    ImageModel,
    KaggleImageModel,
    StandInImageModel,
    open_image_model,
)

SIZE = (256, 128)


def picture(kind: str = "PNG", size: tuple[int, int] = SIZE, **options: Any) -> bytes:
    out = io.BytesIO()
    Image.linear_gradient("L").resize(size).convert("RGB").save(out, kind, **options)
    return out.getvalue()


def kaggle(answer: Any, seen: list[httpx.Request] | None = None) -> KaggleImageModel:
    def handle(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        result = answer(request) if callable(answer) else answer
        assert isinstance(result, httpx.Response)
        return result

    return KaggleImageModel("https://images.test/", "test-token", httpx.MockTransport(handle))


def good() -> httpx.Response:
    return httpx.Response(200, content=picture(), headers={"content-type": "image/png"})


@pytest.mark.parametrize("model", [kaggle(lambda _: good()), StandInImageModel()])
async def test_contract(model: ImageModel) -> None:
    made = await model.create("job-1", "A candle", *SIZE, 7, LIMITS)
    stored = check_generated(made, SIZE, LIMITS.most_bytes)
    changed = await model.edit("job-1", stored, "Make it green", 7, LIMITS)
    with Image.open(io.BytesIO(check_generated(changed, SIZE, LIMITS.most_bytes))) as image:
        assert (image.format, image.size) == ("WEBP", SIZE)


async def test_kaggle_requests() -> None:
    seen: list[httpx.Request] = []
    model = kaggle(lambda _: good(), seen)
    await model.create("job-1", "A candle", *SIZE, 7, LIMITS)
    await model.edit("job-1", b"old", "Greener", 8, LIMITS)
    create, edit = seen
    assert [str(r.url) for r in seen] == [
        "https://images.test/create",
        "https://images.test/edit",
    ]
    assert all(r.headers["authorization"] == "Bearer test-token" for r in seen)
    assert json.loads(create.content) == {
        "job_id": "job-1",
        "prompt": "A candle",
        "width": 256,
        "height": 128,
        "seed": 7,
    }
    assert base64.b64decode(json.loads(edit.content)["image"]) == b"old"


def broken(_: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow")


@pytest.mark.parametrize(
    "answer",
    [
        broken,
        httpx.Response(500),
        httpx.Response(302, headers={"location": "https://elsewhere.test/"}),
        httpx.Response(200, text="<html>Session ended</html>"),
        httpx.Response(200, content=b"x" * 2000, headers={"content-type": "image/png"}),
    ],
)
async def test_problems_that_may_pass(answer: Any) -> None:
    seen: list[httpx.Request] = []
    with pytest.raises(ModelUnavailable):
        await kaggle(answer, seen).create("j", "p", *SIZE, 1, ImageLimits(most_bytes=1000))
    assert len(seen) == 1  # the caller counts attempts


@pytest.mark.parametrize(("status", "code"), [(401, "model_access"), (422, "model_refused")])
async def test_problems_that_will_not_pass(status: int, code: str) -> None:
    with pytest.raises(ModelRefused) as refused:
        await kaggle(httpx.Response(status)).create("j", "p", *SIZE, 1, LIMITS)
    assert refused.value.code == code


async def test_settings() -> None:
    for url, token in (("http://images.test", "t"), ("", "t"), ("https://images.test", "")):
        with pytest.raises(ValueError):
            KaggleImageModel(url, token)
    base: dict[str, Any] = {"mongodb_uri": "mongodb://x", "_env_file": None}
    real = {
        "app_env": "production",
        "coding_model_provider": "compatible",
        "marketplace_provider": "apish",
        "deployment_provider": "off",
        "sandbox_runtime": "runsc",
        "preview_origin": "https://previews.test",
        "preview_signing_secret": "x" * 32,
    }
    with pytest.raises(ValidationError, match="IMAGE_MODEL_PROVIDER"):
        Settings(**base, **real)
    off = Settings(**base, **real, image_model_provider="off")
    async with open_image_model(off) as model:
        assert model is None
    # The license of that text model forbids any business.
    with pytest.raises(ValidationError, match="CODING_MODEL_PROVIDER"):
        Settings(**base, **{**real, "coding_model_provider": "kaggle"}, image_model_provider="off")


def test_unusable_pictures_are_refused() -> None:
    white = io.BytesIO()
    Image.new("RGB", SIZE, "white").save(white, "PNG")
    for data, reason in (
        (picture(size=(128, 128)), "wrong size"),
        (white.getvalue(), "blank"),
        (picture()[:300], "damaged"),
        (b"<svg onload='x'/>", "not a JPEG"),
        (picture("GIF"), "not a JPEG"),
    ):
        with pytest.raises(BadPicture, match=reason):
            check_generated(data, SIZE, LIMITS.most_bytes)
    with pytest.raises(BadPicture, match="larger"):
        check_generated(picture(), SIZE, 10)


def test_stored_pictures_are_small_and_hold_nothing_hidden() -> None:
    noise = Image.effect_noise((1344, 768), 100).convert("RGB")
    assert len(to_webp(noise)) <= MOST_STORED
    exif = Image.Exif()
    exif[0x010E] = "taken at home"
    stored = fit(picture("JPEG", (300, 900), exif=exif), (1024, 1024), LIMITS.most_bytes)
    assert b"taken at home" not in stored
    with Image.open(io.BytesIO(stored)) as image:
        assert image.size == (1024, 1024) and not image.getexif()


def test_descriptions() -> None:
    product = {
        "name": "Beeswax candle",
        "category": "Candles",
        "description": "Warm light.",
        "attributes": [{"name": "Material", "value": "Beeswax"}],
    }
    text = describe("product", None, [product], "On a wooden table")
    for part in ("Beeswax candle", "Material: Beeswax", "On a wooden table", NO_TEXT):
        assert part in text
    assert "Change only what is asked" in instruct("Greener.")


@pytest.mark.parametrize("kind", ["brand", "hero", "banner"])
def test_scenes_never_invite_a_drawn_website(kind: str) -> None:
    brand = {
        "name": "Dharaa",
        "description": "Dharaa is an example.",
        "colors": {"primary": "#0b5fa5", "accent": "#f2c14e"},
        "details": {"style_words": ["calm"]},
    }
    goods = [("Linen shirt", "Tops"), ("Cotton shirt", "Tops"), ("Canvas shoes", "Shoes")]
    products = [{"name": name, "category": category} for name, category in goods]
    text = describe(kind, brand, products, "")
    order = [text.index(name) for name in ("Linen shirt", "Canvas shoes", "Cotton shirt")]
    assert order == sorted(order)  # one from each category first
    for scene in (text, describe(kind, brand, [], "")):
        for word in ("Dharaa", "#", "store", "website"):
            assert word not in scene


def test_colors_in_words() -> None:
    codes = ("#ffffff", "#111111", "#0b5fa5", "#f2c14e", "#dff5e1", "#808080")
    words = ["white", "black", "dark blue", "yellow", "light green", "gray"]
    assert [color_word(code) for code in codes] == words


async def test_photos_come_only_from_the_marketplaces_own_servers() -> None:
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        if "moved" in str(request.url):
            return httpx.Response(302, headers={"location": "http://127.0.0.1/"})
        big = "big" in str(request.url)
        return httpx.Response(200, content=b"x" * (MOST_PHOTO + 1 if big else 3))

    transport = httpx.MockTransport(answer)
    assert await fetch_photo("https://s.alicdn.com/a.jpg", transport) == b"xxx"
    for wrong in (
        "http://s.alicdn.com/a.jpg",
        "https://alicdn.com.evil.test/a.jpg",
        "https://evilalicdn.com/a.jpg",
        "https://s.alicdn.com:8080/a.jpg",
        "https://user@s.alicdn.com/a.jpg",
        "https://127.0.0.1/a.jpg",
    ):
        with pytest.raises(PhotoUnavailable, match="approved"):
            await fetch_photo(wrong, transport)
    assert len(asked) == 1
    for name in ("moved", "big"):
        with pytest.raises(PhotoUnavailable):
            await fetch_photo(f"https://s.alicdn.com/{name}.jpg", transport)
