"""The adapter for services that use OpenAI's request format, without calling a real one."""

import json
from dataclasses import replace
from typing import Any

import httpx
import pytest

from store_builder.core.config import Settings
from store_builder.models_gateway.coding import ModelRefused, ModelRequest, ModelUnavailable
from store_builder.models_gateway.compatible import LONGEST_PAUSE, CompatibleCodingModel
from store_builder.models_gateway.providers import open_coding_model

URL, KEY, NAME = "https://model.test/v1", "test-key", "some-model"
GOOD = {
    "choices": [{"message": {"role": "assistant", "content": '{"a": 1}'}}],
    "usage": {"prompt_tokens": 5, "completion_tokens": 2},
}
REQUEST = ModelRequest(
    job_id="job-1",
    role="business",
    messages=[{"role": "system", "content": "Plan"}, {"role": "user", "content": "{}"}],
    output_schema={"type": "object"},
    max_tokens=100,
)


class Clock:
    """Time that passes only while the adapter waits."""

    def __init__(self) -> None:
        self.now = 100.0
        self.waits: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


def build(
    answers: list[Any],
    seen: list[httpx.Request],
    clock: Clock,
    per_minute: int = 0,
    send_format: bool = False,
) -> CompatibleCodingModel:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        answer = answers[min(len(seen), len(answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        assert isinstance(answer, httpx.Response)
        return answer

    return CompatibleCodingModel(
        URL, KEY, NAME, per_minute, httpx.MockTransport(handle), clock, clock.sleep, send_format
    )


async def ask(answer: Any) -> tuple[Any, list[httpx.Request]]:
    seen: list[httpx.Request] = []
    model = build([answer], seen, Clock())
    try:
        return await model.generate(REQUEST), seen
    except (ModelUnavailable, ModelRefused) as error:
        return error, seen
    finally:
        await model.close()


def failed(status: int, code: str, **headers: str) -> httpx.Response:
    error = {"message": "private words", "code": code}
    return httpx.Response(status, json={"error": error}, headers=headers)


def logged(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Only our own lines, because httpx may write some too."""
    ours = [record for record in caplog.records if record.name.startswith("store_builder")]
    return [getattr(record, "reason", "") for record in ours]


async def test_a_good_answer() -> None:
    reply, [request] = await ask(httpx.Response(200, json=GOOD))
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ('{"a": 1}', 5, 2)
    assert str(request.url) == "https://model.test/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer test-key"
    body = json.loads(request.content)
    assert body["model"] == NAME and body["messages"] == REQUEST.messages
    assert body["stream"] is True and body["max_tokens"] >= 100
    # The service has no use for our own numbers and names.
    assert set(body) == {
        "model",
        "messages",
        "max_tokens",
        "temperature",
        "stream",
        "stream_options",
    }


def pieces(*data: Any, end: str = "data: [DONE]\n\n") -> httpx.Response:
    lines = ": hello\n\n" + "".join(f"data: {json.dumps(one)}\n\n" for one in data) + end
    return httpx.Response(200, text=lines, headers={"content-type": "text/event-stream"})


def piece(text: str | None, end: str | None = None) -> dict[str, Any]:
    return {"choices": [{"delta": {"content": text}, "finish_reason": end}]}


USAGE = {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 9}}


async def test_an_answer_in_pieces() -> None:
    thought = {"choices": [{"delta": {"reasoning_content": "Hm."}, "finish_reason": None}]}
    reply, _ = await ask(pieces(thought, piece('{"a"'), piece(": 1}", "stop"), USAGE))
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ('{"a": 1}', 5, 9)


async def test_a_service_that_only_keeps_the_line_open() -> None:
    clock, seen = Clock(), list[httpx.Request]()

    async def waiting() -> Any:
        for _ in range(100):
            clock.now += 10
            yield b": still here\n\n"

    stuck = httpx.Response(200, content=waiting(), headers={"content-type": "text/event-stream"})
    model = build([stuck, httpx.Response(200, json=GOOD)], seen, clock)
    before = clock.now
    with pytest.raises(ModelUnavailable, match="silent"):
        await model.generate(REQUEST)
    assert clock.now - before <= 110
    # Leaving early may bring a pause, so the next request waits first.
    assert (await model.generate(REQUEST)).text and clock.waits == [LONGEST_PAUSE]
    await model.close()


async def test_a_tool_that_was_never_offered_is_an_empty_answer() -> None:
    call = {"choices": [{"delta": {"tool_calls": [{}]}, "finish_reason": "tool_calls"}]}
    reply, _ = await ask(pieces(call, USAGE))
    assert (reply.text, reply.output_tokens) == ("", 9)


@pytest.mark.parametrize(
    "answer",
    [
        pieces(piece('{"a"'), end=""),
        pieces(piece('{"a"'), {"error": {"message": "private words"}}),
        pieces(["private words"]),
        pieces(*[piece("x" * 60_000)] * 4),
    ],
)
async def test_an_answer_that_stops_halfway_is_not_used(answer: Any) -> None:
    error, _ = await ask(answer)
    assert isinstance(error, ModelUnavailable) and "private words" not in str(error)


async def test_an_answer_without_text_or_numbers() -> None:
    """The caller asks again for an empty answer, and the usage limit still counts it."""
    reply, _ = await ask(httpx.Response(200, json={"choices": [{"message": {"content": None}}]}))
    assert reply.text == "" and reply.input_tokens > 0 and reply.output_tokens == 0


@pytest.mark.parametrize(
    "answer",
    [
        httpx.ConnectError("no route"),
        httpx.ReadTimeout("slow"),
        failed(429, "rate_limited"),
        failed(502, "upstream_error"),
        httpx.Response(302, headers={"location": "https://elsewhere.test/"}),
        httpx.Response(200, text="<html>Closed</html>"),
        httpx.Response(200, json={"choices": []}),
    ],
)
async def test_problems_that_may_pass(answer: Any) -> None:
    error, seen = await ask(answer)
    assert isinstance(error, ModelUnavailable) and len(seen) == 1
    assert "private words" not in str(error)


@pytest.mark.parametrize(
    ("status", "problem", "code"),
    [
        (401, "invalid_api_key", "model_access"),
        (402, "no_balance", "model_access"),
        (403, "free_unavailable", "model_access"),
        (404, "model_not_found", "model_access"),
        (429, "daily_quota_exceeded", "model_access"),
        (429, "insufficient_quota", "model_access"),
        (400, "context_length_exceeded", "model_refused"),
        (413, "body_too_large", "model_refused"),
    ],
)
async def test_problems_that_will_not_pass(
    status: int, problem: str, code: str, caplog: pytest.LogCaptureFixture
) -> None:
    error, seen = await ask(failed(status, problem))
    assert isinstance(error, ModelRefused) and error.code == code and len(seen) == 1
    assert logged(caplog) == [f"status {status} {problem}"]
    assert "private words" not in caplog.text and KEY not in caplog.text


async def test_a_strange_error_code_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    await ask(failed(403, "words from\nthe owner's brief"))
    assert logged(caplog) == ["status 403"]


async def test_requests_keep_to_the_limit_of_the_service() -> None:
    seen: list[httpx.Request] = []
    clock = Clock()
    model = build([httpx.Response(200, json=GOOD)], seen, clock, per_minute=5)
    for _ in range(3):
        await model.generate(REQUEST)
    clock.now += 30  # after a quiet time, nobody has to wait
    await model.generate(REQUEST)
    await model.close()
    assert clock.waits == [12.0, 12.0] and len(seen) == 4


@pytest.mark.parametrize(
    ("wait", "expected"),
    [("20", [20.0]), ("99999", [LONGEST_PAUSE]), ("soon", []), ("-5", []), ("nan", [])],
)
async def test_a_busy_service_is_left_alone_for_as_long_as_it_asks(
    wait: str, expected: list[float]
) -> None:
    clock = Clock()
    answers = [failed(429, "rate_limited", **{"retry-after": wait}), httpx.Response(200, json=GOOD)]
    model = build(answers, [], clock)
    with pytest.raises(ModelUnavailable):
        await model.generate(REQUEST)
    await model.generate(REQUEST)
    await model.close()
    assert clock.waits == expected


@pytest.mark.parametrize(
    ("url", "token", "name"),
    [("http://m.test/v1", "t", "m"), ("", "t", "m"), (URL, "", "m"), (URL, "t", "")],
)
def test_unsafe_or_missing_settings_are_refused(url: str, token: str, name: str) -> None:
    with pytest.raises(ValueError):
        CompatibleCodingModel(url, token, name)


async def test_the_settings_choose_it() -> None:
    settings = Settings(
        _env_file=None,
        mongodb_uri="mongodb://x",
        coding_model_provider="compatible",
        coding_model_url=URL,
        coding_model_token=KEY,
        coding_model_name=NAME,
        coding_model_per_minute=5,
    )
    async with open_coding_model(settings) as model:
        assert isinstance(model, CompatibleCodingModel) and model.name == "compatible"


# The form of an answer


async def ask_forms(*answers: httpx.Response, times: int = 1) -> tuple[Any, list[Any]]:
    """What came back in the end, and which form each request asked for."""
    seen: list[httpx.Request] = []
    model = build(list(answers), seen, Clock(), send_format=True)
    request = replace(REQUEST, send_format=True)
    result: Any = None
    try:
        for _ in range(times):
            try:
                result = await model.generate(request)
            except ModelRefused as error:
                result = error
    finally:
        await model.close()
    forms = [json.loads(one.content).get("response_format", {}).get("type") for one in seen]
    return result, forms


async def test_a_service_that_knows_the_schema() -> None:
    reply, forms = await ask_forms(httpx.Response(200, json=GOOD))
    assert reply.text == '{"a": 1}' and forms == ["json_schema"]


async def test_a_service_that_knows_no_form_is_asked_once() -> None:
    """It gets the same question without a form at once, and later ones never have it."""
    no, yes = failed(400, "unknown_field"), httpx.Response(200, json=GOOD)
    reply, forms = await ask_forms(no, no, yes, times=2)
    assert reply.text == '{"a": 1}'
    assert forms == ["json_schema", "json_object", None, None]


async def test_a_question_that_is_refused_for_itself() -> None:
    """Then the form was not the reason, so the next question asks for it again."""
    result, forms = await ask_forms(failed(400, "bad_words"), times=2)
    assert isinstance(result, ModelRefused) and result.code == "model_refused"
    assert forms == ["json_schema", "json_object", None] * 2


async def test_designs_and_a_setting_that_is_off() -> None:
    for on, wants in ((True, False), (False, True)):
        seen: list[httpx.Request] = []
        model = build([httpx.Response(200, json=GOOD)], seen, Clock(), send_format=on)
        await model.generate(replace(REQUEST, send_format=wants))
        await model.close()
        assert "response_format" not in json.loads(seen[0].content)
