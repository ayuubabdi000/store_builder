"""The app's own adapters against the web part of the model services, without the models."""

import importlib.util
import io
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
from PIL import Image

from store_builder.images.files import check_generated
from store_builder.models_gateway.coding import ModelRefused, ModelRequest, ModelUnavailable
from store_builder.models_gateway.images import LIMITS, RemoteImageModel
from store_builder.models_gateway.remote import RemoteCodingModel

FOLDER = Path(__file__).resolve().parents[4] / "model-services"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, FOLDER / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def generate(body: Any) -> tuple[str, bytes]:
    words = body["messages"][0]["content"]
    if words == "break":
        raise RuntimeError("out of memory: plan")
    if words == "too long":
        raise ValueError("too long")
    answer = {"text": words, "input_tokens": 3, "output_tokens": body["max_tokens"]}
    return "application/json", json.dumps(answer).encode()


def draw(body: Any) -> tuple[str, bytes]:
    out = io.BytesIO()
    size = (body["width"], body["height"]) if "width" in body else (256, 128)
    Image.linear_gradient("L").resize(size).save(out, "PNG")
    return "image/png", out.getvalue()


@pytest.fixture
def service() -> httpx.ASGITransport:
    actions = {"/generate": generate, "/create": draw, "/edit": draw}
    return httpx.ASGITransport(load("model_web").create_web("test", actions))


async def ask(service: Any, words: str = "Hello") -> Any:
    model = RemoteCodingModel("https://model.test", "key.secret", service)
    messages: Any = [{"role": "user", "content": words}]
    return await model.generate(ModelRequest("job-1", "brand", messages, {}, 50))


async def test_text_and_pictures_reach_the_app(service: Any) -> None:
    reply = await ask(service)
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ("Hello", 3, 50)
    model = RemoteImageModel("https://model.test", "key.secret", service)
    made = await model.create("job-1", "A candle", 256, 128, 1, LIMITS)
    stored = check_generated(made, (256, 128), LIMITS.most_bytes)
    changed = await model.edit("job-1", stored, "Greener", 2, LIMITS)
    check_generated(changed, (256, 128), LIMITS.most_bytes)


async def test_problems_are_told_apart(service: Any) -> None:
    with pytest.raises(ModelRefused) as refused:
        await ask(service, "too long")
    assert refused.value.code == "model_refused"
    with pytest.raises(ModelUnavailable):
        await ask(service, "break")
    assert (await ask(service)).text == "Hello"  # one failure does not stop the service


async def test_broken_requests(service: Any, capsys: pytest.CaptureFixture[str]) -> None:
    async with httpx.AsyncClient(transport=service, base_url="https://model.test") as client:
        assert (await client.post("/other", json={})).status_code == 404
        assert (await client.get("/docs")).status_code == 404
        assert (await client.post("/generate", content=b"{")).status_code == 422
        assert (await client.post("/generate", json={"secret": "plan"})).status_code == 422
        big = b"x" * (load("model_web").MOST_BODY + 1)
        assert (await client.post("/generate", content=big)).status_code == 413
        messages = [{"content": "break"}]
        broken = await client.post("/generate", json={"messages": messages})
        assert broken.status_code == 500
    assert "plan" not in capsys.readouterr().out


def test_strangers_cannot_wake_the_models() -> None:
    source = (FOLDER / "modal_app.py").read_text("utf-8")
    compile(source, "modal_app.py", "exec")
    assert source.count("@modal.asgi_app(") == source.count("requires_proxy_auth=True)") == 2
    assert source.count('"max_containers": 1') == 1
