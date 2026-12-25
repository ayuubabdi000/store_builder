"""Opens the pages of a changed store in a sandbox (FR-028).

A build does not run the pages, because they read their products on every visit. Code can pass
the build and still fail for shoppers, so each kind of page is opened once.
"""

import asyncio
import base64
import logging
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from html import unescape

from store_builder.sandbox.checks import CheckResult, pack, readable
from store_builder.sandbox.provider import SandboxBroken, SandboxProvider, SandboxUnavailable

logger = logging.getLogger(__name__)
CHECK = "pages"
LONGEST = 240.0  # seconds, with building it again
LONGEST_PAGE = 25.0
Read = Callable[[object, object], Awaitable[tuple[int, str, bytes]]]  # method and path


async def open_pages(
    sandboxes: SandboxProvider,
    files: Mapping[str, bytes],
    public_id: str,
    read: Read,
    paths: Sequence[str],
    must_show: str,
    longest: float = LONGEST,
) -> CheckResult:
    """`read` answers what the store asks from its catalog. Every page has to show `must_show`."""
    started = time.monotonic()
    problems: list[str] = []
    try:
        async with asyncio.timeout(longest), sandboxes.open("preview") as box:
            await box.send({"files": pack(files), "store": public_id})
            opened = -1  # the page that was asked for last
            while opened < len(paths):
                async with asyncio.timeout(None if opened < 0 else LONGEST_PAGE):
                    message = await box.receive()
                if message is None:
                    problems.append("The store stopped while its pages were opened.")
                    break
                if message.get("problem") == "outdated":
                    raise SandboxUnavailable("the sandbox image is older than the storefront")
                if message.get("problem"):
                    problems += readable(str(message.get("output", "")))
                    break
                if "catalog" in message:
                    status, kind, body = await read(message.get("method"), message.get("path"))
                    content = base64.b64encode(body).decode()
                    answer = {"status": status, "type": kind, "body": content}
                    await box.send({"catalog": message["catalog"], **answer})
                    continue
                if message.get("page") == opened and opened >= 0:
                    if problem := _page_problem(message, must_show):
                        problems.append(f"The page {paths[opened]} {problem}")
                elif message.get("ready") is not True or opened >= 0:
                    continue
                opened += 1
                if opened < len(paths):
                    page = {"page": opened, "method": "GET", "path": paths[opened], "headers": {}}
                    await box.send(page)
    except TimeoutError:
        problems.append("The pages took too long to open.")
    except (SandboxBroken, ValueError) as problem:
        logger.warning("sandbox ignored", extra={"reason": str(problem)})
        problems.append("The result could not be read.")
    return CheckResult(CHECK, not problems, problems, round(time.monotonic() - started, 1))


def _page_problem(message: Mapping[str, object], must_show: str) -> str | None:
    if message.get("status") != 200:
        return "failed while it was shown. Look for code that fails with real products."
    text = unescape(base64.b64decode(str(message.get("body", ""))).decode(errors="replace"))
    if must_show not in text:
        return "does not show that this is a test store."
    # Next.js answers 200 when only a part of a page fails, and marks that part.
    if 'data-dgst="' in text:
        return "has a part that failed. Look for code that fails with real products."
    return None
