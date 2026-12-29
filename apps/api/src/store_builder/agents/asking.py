"""Asks the model for one structured answer, with at most three attempts (FR-008, FR-009)."""

import asyncio
import inspect
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, ValidationError

from store_builder.agents.schemas import Agent
from store_builder.core.events import record_event
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.models_gateway.coding import (
    Message,
    ModelRefused,
    ModelReply,
    ModelRequest,
    ModelUnavailable,
)

logger = logging.getLogger(__name__)
ATTEMPTS = 3
MAX_PROBLEMS = 12


DESIGNERS: tuple[Agent, ...] = ("design", "code")


class EmptyAnswer(ModelUnavailable):
    """Some models think and then say nothing, or try to use a tool that they do not have."""


ANSWER_NOW = "Your answer was empty. You have no tools. Reply with the JSON object now."


async def ask_model[T: BaseModel](
    job: ClaimedJob,
    agent: Agent,
    instructions: str,
    data: dict[str, Any],
    output: type[T],
    find_problems: Callable[[T], list[str] | Awaitable[list[str]]],
    *,
    max_tokens: int = 1500,
    seconds: float = 120.0,
    remember: int = 12_000,
    give_up: str = "model_output_invalid",
    repair: Callable[[T], T] | None = None,
    form: dict[str, Any] | None = None,
) -> T:
    """`data` is untrusted, so it travels apart from the instructions.

    `repair` may correct the last answer when the model cannot. It has to pass the same checks.
    `remember` is how many letters of a wrong answer the model sees again, and `give_up` is the
    failure when the last answer is wrong too. `form` is the schema that the service gets, if the
    instructions describe another shape than `output` has.
    """
    base: list[Message] = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
    ]
    messages, failure = base, "model_unavailable"
    for attempt in range(1, ATTEMPTS + 1):
        problems: list[str] = []
        reply: ModelReply | None = None
        try:
            again = attempt > 1
            reply = await _generate(
                job, agent, messages, form or output.model_json_schema(), max_tokens, seconds, again
            )
        except ModelUnavailable as exc:
            failure = "model_unavailable"
            if isinstance(exc, EmptyAnswer):
                messages = [*messages, {"role": "user", "content": ANSWER_NOW}]
            logger.warning("model unavailable", extra={**job.log_fields, "reason": str(exc)})
        except ModelRefused as exc:
            await _record(job, agent, attempt, exc.code)
            raise JobFailed(exc.code) from exc
        if reply is not None:
            failure = give_up
            result, problems = _read(reply.text, output)
            if result is not None:
                problems = await _found(find_problems(result))
                if not problems:
                    await _record(job, agent, attempt, "accepted")
                    return result
                if repair and attempt == ATTEMPTS:
                    result = repair(result)
                    if not await _found(find_problems(result)):
                        await _record(job, agent, attempt, "repaired", problems)
                        return result
            messages = [
                *base,
                {"role": "assistant", "content": reply.text[:remember]},
                {"role": "user", "content": _correction(problems)},
            ]
        await _record(job, agent, attempt, failure, problems)
        if reply is None and attempt < ATTEMPTS:
            # Nobody waits in front of a design, and a busy service needs time to recover.
            patience = 5 if agent in DESIGNERS else 1
            await asyncio.sleep(job.services.retry_delay(attempt) * patience)
    raise JobFailed(failure)


async def _found(problems: list[str] | Awaitable[list[str]]) -> list[str]:
    return await problems if inspect.isawaitable(problems) else problems


async def _generate(
    job: ClaimedJob,
    agent: Agent,
    messages: list[Message],
    form: dict[str, Any],
    limit: int,
    seconds: float,
    again: bool,
) -> ModelReply:
    services = job.services
    left = services.most_text(job.kind, design=agent in DESIGNERS) - sum(
        job.usage.get(name, 0) for name in ("input_tokens", "output_tokens")
    )
    # About four characters to a token. The service reports the exact number afterwards.
    left -= sum(len(message["content"]) for message in messages) // 4
    if left <= 0:
        raise JobFailed("usage_limit")
    request = ModelRequest(
        job_id=str(job.id),
        role=agent,
        messages=messages,
        output_schema=form,
        max_tokens=min(limit, left),
        timeout_seconds=seconds,
        send_format=agent not in DESIGNERS,  # their answers are whole files, and work as they are
    )
    async with services.model_turn:
        began = time.monotonic()  # without waiting for its turn
        try:
            async with asyncio.timeout(request.timeout_seconds):
                reply = await services.model.generate(request)
        except TimeoutError as exc:
            raise ModelUnavailable("timeout") from exc
        took = time.monotonic() - began
    tokens = (reply.input_tokens, reply.output_tokens)
    await job.add_usage(services.model.name, *tokens, agent, took, again)
    if not reply.text.strip():
        raise EmptyAnswer("the answer was empty")
    return reply


def _read[T: BaseModel](text: str, output: type[T]) -> tuple[T | None, list[str]]:
    # Models often wrap JSON in a code block or add a sentence around it.
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None, ["Reply with one JSON object and nothing else."]
    try:
        # Some answers go on after the object, so only the first one counts.
        _, length = json.JSONDecoder().raw_decode(text[start:])
        end = start + length - 1
    except json.JSONDecodeError:
        pass  # the check below says what is wrong
    try:
        return output.model_validate_json(text[start : end + 1]), []
    except ValidationError as exc:
        return None, [
            f"{'.'.join(str(part) for part in error['loc']) or 'reply'}: {error['msg']}"
            for error in exc.errors(include_input=False, include_url=False)[:MAX_PROBLEMS]
        ]


def _correction(problems: list[str]) -> str:
    listed = "\n".join(f"- {problem}" for problem in problems)
    return f"Fix these problems, and reply with the complete corrected JSON object:\n{listed}"


async def _record(
    job: ClaimedJob, agent: Agent, attempt: int, result: str, problems: list[str] | None = None
) -> None:
    event = job.event(
        "agent.attempt", agent=agent, attempt=attempt, result=result, problems=problems or []
    )
    await record_event(job.store, event)
