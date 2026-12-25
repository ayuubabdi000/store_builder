"""A sandbox that only pretends, for tests of everything around it."""

import asyncio
import base64
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from typing import Any

NOTICE = "This is a test store. Orders are not real."
GOOD = [
    {"check": "types", "ok": True, "output": "", "seconds": 1.5},
    {"check": "build", "ok": True, "output": "", "seconds": 9},
]


def page(text: str, status: int = 200) -> dict[str, Any]:
    return {"status": status, "headers": {}, "body": base64.b64encode(text.encode()).decode()}


class FakeSandboxes:
    """Answers every sandbox with the same messages, and remembers what it was given."""

    def __init__(self, *messages: Any) -> None:
        self.messages = messages or GOOD
        self.sent: list[dict[str, Any]] = []
        self.open_now = 0
        # What the pages of a changed store look like.
        self.page: Callable[[dict[str, Any]], dict[str, Any]] = lambda _: page(NOTICE)

    @asynccontextmanager
    async def open(self, program: str) -> AsyncIterator[Any]:
        if program == "preview" and self.messages is GOOD:
            self.open_now += 1
            try:
                async with FakeStore(lambda message: self.page(message)).open(program) as box:
                    yield box
            finally:
                self.open_now -= 1
            return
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


class FakeStore:
    """Previews that start at once and show whatever `page` returns."""

    def __init__(self, page: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        self.page = page
        self.sent: list[dict[str, Any]] = []
        self.starts = self.open_now = 0
        self.programs: list[str] = []
        self.problem: dict[str, Any] | None = None  # what new ones say instead of starting
        self.boxes: list[_FakeStoreBox] = []

    @asynccontextmanager
    async def open(self, program: str) -> AsyncIterator["_FakeStoreBox"]:
        self.starts += 1
        self.programs.append(program)
        self.open_now += 1
        box = _FakeStoreBox(self)
        self.boxes.append(box)
        try:
            yield box
        finally:
            self.open_now -= 1


class _FakeStoreBox:
    def __init__(self, store: FakeStore) -> None:
        self.store = store
        self.queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        self.files: dict[str, str] = {}

    async def send(self, message: Mapping[str, Any]) -> None:
        self.store.sent.append(dict(message))
        if "files" in message:
            self.files = message["files"]
            await self.queue.put(self.store.problem or {"ready": True})
        elif "page" in message:
            await self.queue.put(
                {"page": message["page"], **self.store.page({**message, "files": self.files})}
            )

    async def receive(self) -> dict[str, Any] | None:
        return await self.queue.get()
