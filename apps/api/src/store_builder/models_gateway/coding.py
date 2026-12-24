"""The interface every coding model adapter follows.

Adapters make one attempt and never retry, because the caller counts attempts (FR-009).
"""

from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypedDict


class Message(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class ModelRequest:
    job_id: str
    role: str  # the agent that is asking
    messages: list[Message]
    output_schema: dict[
        str, Any
    ]  # a help for services that support it. Answers are always checked.
    max_tokens: int
    # Long enough for a sleeping service to wake up. Modal gives up after 150.
    timeout_seconds: float = 145.0


@dataclass(frozen=True)
class ModelReply:
    text: str
    input_tokens: int
    output_tokens: int


class ModelUnavailable(Exception):
    """A timeout, a busy service, or a service error. Trying again can help."""


class ModelRefused(Exception):
    """Trying again cannot help. The code is one of the job failure codes."""

    def __init__(self, code: Literal["model_access", "model_refused"]) -> None:
        super().__init__(code)
        self.code = code


class CodingModel(Protocol):
    @property
    def name(self) -> str: ...

    async def generate(self, request: ModelRequest) -> ModelReply: ...
