"""A sandbox that only pretends, for tests of everything around it."""

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

GOOD = [
    {"check": "types", "ok": True, "output": "", "seconds": 1.5},
    {"check": "build", "ok": True, "output": "", "seconds": 9},
]


class FakeSandboxes:
    """Answers every sandbox with the same messages, and remembers what it was given."""

    def __init__(self, *messages: Any) -> None:
        self.messages = messages or GOOD
        self.sent: list[dict[str, Any]] = []
        self.open_now = 0

    @asynccontextmanager
    async def open(self, program: str) -> AsyncIterator["FakeSandboxes"]:
        self.waiting = list(self.messages)
        self.open_now += 1
        try:
            yield self
        finally:
            self.open_now -= 1

    async def send(self, message: Mapping[str, Any]) -> None:
        self.sent.append(dict(message))

    async def receive(self) -> dict[str, Any] | None:
        message = self.waiting.pop(0) if self.waiting else None
        if isinstance(message, BaseException):
            raise message
        return message
