"""The app's own adapters against the web service from the Kaggle notebook, without the models."""

import http.client
import importlib.util
import io
import json
import socket
import time
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
from PIL import Image

from store_builder.images.files import check_generated
from store_builder.models_gateway.coding import ModelRefused, ModelRequest, ModelUnavailable
from store_builder.models_gateway.images import LIMITS, KaggleImageModel
from store_builder.models_gateway.kaggle import KaggleCodingModel

FOLDER = Path(__file__).resolve().parents[4] / "model-services"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"model_service_{name}", FOLDER / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def generate(body: Any) -> tuple[str, bytes]:
    words = body["messages"][0]["content"]
    if words == "break":
        raise RuntimeError("out of memory")
    answer = {"text": words, "input_tokens": 3, "output_tokens": body["max_tokens"]}
    return "application/json", json.dumps(answer).encode()


def draw(body: Any) -> tuple[str, bytes]:
    out = io.BytesIO()
    size = (body["width"], body["height"]) if "width" in body else (256, 128)
    Image.linear_gradient("L").resize(size).save(out, "PNG")
    return "image/png", out.getvalue()


@pytest.fixture
def service() -> Iterator[Any]:
    actions = {"/generate": generate, "/create": draw, "/edit": draw}
    running = load("service").Service("test", 0, "right-token", actions)
    yield running
    running.stop()


async def ask(service: Any, words: str = "Hello", stranger: bool = False) -> Any:
    token = "wrong-token" if stranger else "right-token"
    model = KaggleCodingModel(f"http://127.0.0.1:{service.port}", token)
    messages: Any = [{"role": "user", "content": words}]
    try:
        return await model.generate(ModelRequest("job-1", "brand", messages, {}, 50))
    finally:
        await model.close()


async def test_text_and_pictures_reach_the_app(service: Any) -> None:
    reply = await ask(service)
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ("Hello", 3, 50)
    model = KaggleImageModel(f"http://127.0.0.1:{service.port}", "right-token")
    made = await model.create("job-1", "A candle", 256, 128, 1, LIMITS)
    stored = check_generated(made, (256, 128), LIMITS.most_bytes)
    changed = await model.edit("job-1", stored, "Greener", 2, LIMITS)
    check_generated(changed, (256, 128), LIMITS.most_bytes)
    await model.close()


async def test_problems_are_told_apart(service: Any) -> None:
    with pytest.raises(ModelRefused) as refused:
        await ask(service, stranger=True)
    assert refused.value.code == "model_access" and service.answered == 0
    with pytest.raises(ModelUnavailable):
        await ask(service, "break")
    assert (await ask(service)).text == "Hello"  # one failure does not stop the service


def test_strangers_and_broken_requests(service: Any, capsys: pytest.CaptureFixture[str]) -> None:
    url = f"http://127.0.0.1:{service.port}"
    mine = {"Authorization": "Bearer right-token"}
    assert httpx.get(f"{url}/health").text == "ok"
    assert httpx.post(f"{url}/generate", json={}).status_code == 401
    assert httpx.post(f"{url}/other", json={}, headers=mine).status_code == 404
    assert httpx.post(f"{url}/generate", content=b"{", headers=mine).status_code == 422
    assert httpx.post(f"{url}/generate", json={"secret": "plan"}, headers=mine).status_code == 422
    client = http.client.HTTPConnection("127.0.0.1", service.port, timeout=10)
    big = {**mine, "Content-Length": str(50 * 1024 * 1024)}
    client.request("POST", "/generate", headers=big)  # refused before anything is read
    assert client.getresponse().status == 413
    client.close()
    printed = capsys.readouterr().out
    assert "right-token" not in printed and "plan" not in printed


def test_a_refusal_arrives_while_the_request_is_still_sent(service: Any) -> None:
    head = b"POST /generate HTTP/1.1\r\nHost: x\r\nContent-Length: 200000\r\n\r\n"
    with socket.create_connection(("127.0.0.1", service.port), timeout=10) as caller:
        caller.sendall(head + b"x" * 100_000)
        time.sleep(0.3)  # the answer is on its way, and the caller has not looked yet
        caller.sendall(b"x" * 100_000)
        time.sleep(0.1)
        assert caller.recv(1000).split()[1] == b"401"


def test_the_notebook_is_current_and_its_settings_fit_the_app() -> None:
    built = load("make_notebook").build()
    saved = json.loads((FOLDER / "store_builder_models.ipynb").read_text("utf-8"))
    assert saved == built, "Run: python model-services/make_notebook.py"
    for cell in built["cells"][2:]:
        compile(cell["source"], cell["id"], "exec")
    start = load("start")
    log = "POST https://api.trycloudflare.com/tunnel\n| https://two-words.trycloudflare.com |"
    assert start.find_address(log) == "https://two-words.trycloudflare.com"

    class One:
        token = "t"

    printed = start.settings(One, "https://a.trycloudflare.com", One, "https://b.trycloudflare.com")
    names = [line.split("=")[0] for line in printed.splitlines()]
    assert names == [
        f"{kind}_MODEL_{part}"
        for kind in ("CODING", "IMAGE")
        for part in ("PROVIDER", "URL", "TOKEN")
    ]
