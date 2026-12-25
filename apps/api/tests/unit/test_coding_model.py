"""Every adapter follows the same contract, and none of them retries."""

import json
from typing import Any

import httpx
import pytest

from store_builder.core.config import Settings
from store_builder.models_gateway.coding import ModelRefused, ModelRequest, ModelUnavailable
from store_builder.models_gateway.kaggle import KaggleCodingModel

GOOD = {"text": "{}", "input_tokens": 5, "output_tokens": 2}
REQUEST = ModelRequest(
    job_id="job-1",
    role="business",
    messages=[{"role": "system", "content": "Plan"}, {"role": "user", "content": "{}"}],
    output_schema={},
    max_tokens=100,
)


async def ask(respond: Any) -> tuple[Any, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        result = respond(request) if callable(respond) else respond
        return result

    model = KaggleCodingModel("https://model.test/", "test-token", httpx.MockTransport(handle))
    try:
        return await model.generate(REQUEST), seen
    except (ModelUnavailable, ModelRefused) as error:
        return error, seen
    finally:
        await model.close()


async def test_a_good_answer() -> None:
    reply, [request] = await ask(httpx.Response(200, json=GOOD))
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ("{}", 5, 2)
    assert str(request.url) == "https://model.test/generate"
    assert request.headers["authorization"] == "Bearer test-token"
    body = json.loads(request.content)
    assert (body["job_id"], body["max_tokens"]) == ("job-1", 100)
    assert "test-token" not in request.content.decode()


def broken_connection(_: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("no route")


def too_slow(_: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow")


@pytest.mark.parametrize(
    "response",
    [
        broken_connection,
        too_slow,
        httpx.Response(500),
        httpx.Response(429),
        httpx.Response(302, headers={"location": "https://elsewhere.test/"}),
        httpx.Response(200, text="<html>Session ended</html>"),
        httpx.Response(200, json={**GOOD, "output_tokens": -1}),
    ],
)
async def test_problems_that_may_pass(response: Any) -> None:
    error, seen = await ask(response)
    assert isinstance(error, ModelUnavailable)
    assert len(seen) == 1


@pytest.mark.parametrize(("status", "code"), [(401, "model_access"), (422, "model_refused")])
async def test_problems_that_will_not_pass(status: int, code: str) -> None:
    error, seen = await ask(httpx.Response(status))
    assert isinstance(error, ModelRefused) and error.code == code
    assert len(seen) == 1


@pytest.mark.parametrize(
    ("url", "token"), [("http://model.test", "t"), ("", "t"), ("https://m.test", "")]
)
def test_unsafe_or_missing_settings_are_refused(url: str, token: str) -> None:
    with pytest.raises(ValueError):
        KaggleCodingModel(url, token)


def test_production_needs_a_real_model() -> None:
    with pytest.raises(ValueError, match="CODING_MODEL_PROVIDER"):
        Settings(app_env="production", mongodb_uri="mongodb://x", coding_model_provider="stand_in")
