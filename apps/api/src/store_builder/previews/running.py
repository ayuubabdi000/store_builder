"""Stores that run in a sandbox, so that their owners or shoppers can look at them.

The sandbox has no network. This sends it each page request, and answers what it asks from the
catalog. Everything that it returns is untrusted.
"""

import asyncio
import base64
import logging
import time
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from itertools import count
from typing import Any, Literal
from uuid import UUID

from store_builder.commerce.versions import VersionError, rebuild
from store_builder.core.database import StoreData
from store_builder.sandbox.checks import pack
from store_builder.sandbox.provider import (
    Box,
    SandboxBroken,
    SandboxProvider,
    SandboxUnavailable,
)
from store_builder.sandbox.proxy import read_catalog

logger = logging.getLogger(__name__)
LONGEST_START = 180.0  # seconds
LONGEST = 30 * 60.0
LONGEST_PAGE = 25.0
MOST = 2  # previews at once, because each may use 2 GB of memory


@dataclass(frozen=True)
class Page:
    status: int
    headers: Mapping[str, str]
    body: bytes


class PageFailed(Exception):
    """The store did not answer properly."""


class AllBusy(Exception):
    """Every place is taken by a preview that is still starting."""


class Preview:
    """One store in one sandbox, from the first request until it ends."""

    def __init__(
        self,
        sandboxes: SandboxProvider,
        store: StoreData,
        version_id: UUID,
        program: Literal["preview", "shop"] = "preview",
        extra: Mapping[str, bytes] | None = None,  # files that are not part of the version
    ) -> None:
        self._program, self._extra = program, extra or {}
        self.state: Literal["starting", "ready", "failed", "ended"] = "starting"
        self.last_used = time.monotonic()
        self._store, self._version_id = store, version_id
        self.store_id = store.store_id
        self._numbers = count(1)
        self._pages: dict[int, asyncio.Future[Page]] = {}
        self._answers: set[asyncio.Task[None]] = set()
        self._box: Box | None = None
        self.task = asyncio.create_task(self._run(sandboxes))

    @property
    def busy(self) -> int:
        """How many pages it is making now."""
        return len(self._pages)

    async def _run(self, sandboxes: SandboxProvider) -> None:
        about = {"version_id": self._version_id, "store_id": self._store.store_id}
        reason = ""
        try:
            async with asyncio.timeout(LONGEST_START) as clock:
                files = {**await rebuild(self._store, self._version_id), **self._extra}
                public_id = (await self._store.about())["public_id"]
                async with sandboxes.open(self._program) as box:
                    self._box = box
                    await box.send({"files": pack(files), "store": public_id})
                    while (message := await box.receive()) is not None:
                        if problem := message.get("problem"):
                            reason = f"{problem}: {str(message.get('output', ''))[-500:]}"
                            break
                        if message.get("ready") and self.state == "starting":
                            self.state = "ready"
                            # A published store stays open. A preview ends after a while.
                            end = asyncio.get_running_loop().time() + LONGEST
                            clock.reschedule(end if self._program == "preview" else None)
                            logger.info(f"{self._program} ready", extra=about)
                        elif "catalog" in message:
                            self._start_answer(box, public_id, message)
                        elif "page" in message:
                            self._finish_page(message)
        except TimeoutError:
            reason = "it took too long"
        except (SandboxUnavailable, SandboxBroken, VersionError) as problem:
            reason = str(problem)
        except Exception:
            logger.exception("preview stopped by an unexpected error", extra=about)
        finally:
            if self.state == "starting":
                logger.warning(f"{self._program} failed", extra={**about, "reason": reason})
            self.state = "failed" if self.state == "starting" else "ended"
            for answer in self._answers:
                answer.cancel()
            for page in self._pages.values():
                page.cancel()

    def _start_answer(self, box: Box, public_id: str, asked: Mapping[str, Any]) -> None:
        async def answer() -> None:
            try:
                found = await read_catalog(
                    self._store, public_id, asked.get("method"), asked.get("path")
                )
            except Exception:
                logger.exception("could not read the catalog for a preview")
                found = (503, "application/json", b"{}")
            status, kind, body = found
            content = base64.b64encode(body).decode()
            await box.send(
                {"catalog": asked["catalog"], "status": status, "type": kind, "body": content}
            )

        task = asyncio.create_task(answer())
        self._answers.add(task)
        task.add_done_callback(self._answers.discard)

    def _finish_page(self, message: Mapping[str, Any]) -> None:
        number = message.get("page")
        waiting = self._pages.get(number) if isinstance(number, int) else None
        if waiting is None or waiting.done():
            return
        try:
            status = int(message["status"])
            if not 200 <= status <= 599:
                raise ValueError("no such status")
            headers = {str(k).lower(): str(v) for k, v in message["headers"].items()}
            waiting.set_result(Page(status, headers, base64.b64decode(message["body"])))
        except (KeyError, ValueError, TypeError, AttributeError):
            waiting.set_exception(PageFailed("unreadable page"))

    async def read(self, method: str, path: str, headers: Mapping[str, str]) -> Page:
        self.last_used = time.monotonic()
        if self.state != "ready" or self._box is None:
            raise PageFailed("not running")
        number = next(self._numbers)
        page: asyncio.Future[Page] = asyncio.get_running_loop().create_future()
        self._pages[number] = page
        try:
            async with asyncio.timeout(LONGEST_PAGE):
                await self._box.send(
                    {"page": number, "method": method, "path": path, "headers": dict(headers)}
                )
                return await page
        except TimeoutError as slow:
            raise PageFailed("too slow") from slow
        except asyncio.CancelledError:
            if page.cancelled() and self.state != "ready":
                raise PageFailed("the preview ended") from None
            raise
        finally:
            del self._pages[number]


class Previews:
    """At most one preview of each version, and only a few in total."""

    def __init__(self, sandboxes: SandboxProvider, most: int = MOST) -> None:
        self._sandboxes, self._most = sandboxes, most
        self._running: dict[UUID, Preview] = {}

    def show(self, store: StoreData, version_id: UUID, *, again: bool = False) -> Preview:
        """The preview of this version, started if needed. `again` forgets an earlier failure."""
        found = self._running.get(version_id)
        if found and found.state != "ended" and not (again and found.state == "failed"):
            return found
        self._running = {
            key: one for key, one in self._running.items() if one.state in ("starting", "ready")
        }
        if len(self._running) >= self._most:
            ready = [(one.last_used, key) for key, one in self._running.items()]
            ready = [(used, key) for used, key in ready if self._running[key].state == "ready"]
            if not ready:
                raise AllBusy
            self._running.pop(min(ready)[1]).task.cancel()
        started = self._running[version_id] = Preview(self._sandboxes, store, version_id)
        return started

    async def close(self) -> None:
        tasks = [one.task for one in self._running.values()]
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
