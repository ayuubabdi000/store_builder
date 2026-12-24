"""Type and build checks, with results that a person can read (FR-028)."""

import asyncio
import base64
import logging
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, field

from store_builder.sandbox.provider import SandboxBroken, SandboxProvider, SandboxUnavailable

logger = logging.getLogger(__name__)
CHECKS = ("types", "build")  # in this order. A failed check ends the run.
LONGEST = 300.0  # seconds for all checks together
MOST_PROBLEMS = 10
TYPE_PROBLEM = re.compile(r"^(\S+?)\((\d+),\d+\): error TS\d+: (.+)$", re.MULTILINE)
COLORS = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
ERROR = re.compile(r"error|failed|not found|can't|cannot", re.IGNORECASE)


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    problems: list[str] = field(default_factory=list)  # what is wrong, and where
    seconds: float = 0.0


def pack(files: Mapping[str, bytes]) -> dict[str, str]:
    return {path: base64.b64encode(content).decode() for path, content in files.items()}


def readable(output: str) -> list[str]:
    """The useful lines of a tool's output, at most ten."""
    output = COLORS.sub("", output).replace("/app/work/", "")
    found = [f"{file}, line {line}: {text}" for file, line, text in TYPE_PROBLEM.findall(output)]
    if not found:
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        first = next((i for i, line in enumerate(lines) if ERROR.search(line)), 0)
        found = lines[first:]
    return [line[:300] for line in found[:MOST_PROBLEMS]] or ["It stopped without saying why."]


async def check_store(
    sandboxes: SandboxProvider, files: Mapping[str, bytes], longest: float = LONGEST
) -> list[CheckResult]:
    """Runs every check in one new sandbox. The store passed only if all of CHECKS passed."""
    results: list[CheckResult] = []
    started = time.monotonic()

    def stopped(reason: str) -> list[CheckResult]:
        seconds = round(time.monotonic() - started, 1)
        return [*results, CheckResult(CHECKS[len(results)], False, [reason], seconds)]

    try:
        async with asyncio.timeout(longest), sandboxes.open("check") as box:
            await box.send({"files": pack(files)})
            while len(results) < len(CHECKS):
                message = await box.receive()
                if message is None:
                    return stopped("It stopped early. It may have used too much memory.")
                if message.get("problem"):
                    raise SandboxUnavailable("the sandbox image is older than the storefront")
                if message.get("check") != CHECKS[len(results)]:
                    raise SandboxBroken("an unexpected check")
                passed, seconds = message.get("ok") is True, message.get("seconds")
                problems = [] if passed else readable(str(message.get("output", "")))
                took = float(seconds) if isinstance(seconds, int | float) else 0.0
                results.append(CheckResult(message["check"], passed, problems, took))
                if not passed:
                    break
    except TimeoutError:
        return stopped(f"It took longer than {longest:.0f} seconds.")
    except SandboxBroken as problem:
        logger.warning("sandbox ignored", extra={"reason": str(problem)})
        return stopped("Its result could not be read.")
    return results


def passed(results: list[CheckResult]) -> bool:
    return [result.name for result in results if result.passed] == list(CHECKS)
