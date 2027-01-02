"""Finds out how many page views one store can take (015, Story 6).

It opens pages of a store, more and more of them, until they get slow. Meanwhile it looks at a
second store on the same server. It refuses everything that is not a
test copy with invented stores. It buys and orders nothing.

    python tests/load/run.py http://busy.shops.localhost:8203 --neighbor http://quiet.shops.localhost:8203

Run it from another computer than the one that is measured. Otherwise both share the processor, and
the result is lower than the truth.
"""

import argparse
import asyncio
import json
import random  # only for pretended people
import re
import ssl
import sys
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

SLOW = 3.0  # seconds. 95 of 100 pages must be faster.
WRONG = 0.01  # the share of pages that may fail
STEPS = (2, 5, 10, 20, 30, 40, 60, 80, 120, 160, 240, 320, 480, 640)  # page views a second
LASTS = 8.0  # seconds for each step
LOCAL = re.compile(r"(?:.+\.)?(?:localhost|test)|127\.0\.0\.1")
LINK = re.compile(r'href="(/products/[a-z0-9-]+)"')


class Refused(Exception):
    """This is no test copy."""


def looks_like_a_copy(address: str) -> bool:
    """A name of this computer, or one with "copy" as a part of its own, as infra/copy makes it."""
    host = (urlsplit(address).hostname or "").lower()
    return bool(LOCAL.fullmatch(host)) or "copy" in host.split(".")


def check(address: str, health: dict[str, Any]) -> None:
    """Both have to fit: the address, and what the program behind it says about itself."""
    if not looks_like_a_copy(address):
        raise Refused(f"{address} is not the address of a test copy.")
    if health.get("copy") is not True:
        raise Refused(f"{address} does not say that it is a test copy.")


@dataclass
class Reply:
    status: int
    headers: dict[str, str]
    body: bytes


class Lines:
    """Connections that are used again, as browsers do. Small, so that it costs little itself."""

    def __init__(self, address: str) -> None:
        parts = urlsplit(address)
        self.host, self.origin = parts.netloc, f"{parts.scheme}://{parts.netloc}"
        name = parts.hostname or ""
        self._where = "127.0.0.1" if LOCAL.fullmatch(name) else name
        self._port = parts.port or (443 if parts.scheme == "https" else 80)
        self._tls = ssl.create_default_context() if parts.scheme == "https" else None
        self._name = name if self._tls else None
        self._free: list[tuple[asyncio.StreamReader, asyncio.StreamWriter]] = []

    async def ask(self, path: str, method: str = "GET", body: bytes = b"", **headers: str) -> Reply:
        again = bool(self._free)
        line = self._free.pop() if again else await self._open()
        try:
            return await self._ask(line, path, method, body, headers)
        except (ConnectionError, asyncio.IncompleteReadError):
            line[1].close()
            if not again:
                raise
            return await self._ask(await self._open(), path, method, body, headers)
        except BaseException:
            line[1].close()
            raise

    async def _open(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        return await asyncio.open_connection(
            self._where, self._port, ssl=self._tls, server_hostname=self._name
        )

    async def _ask(
        self, line: Any, path: str, method: str, body: bytes, headers: dict[str, str]
    ) -> Reply:
        reader, writer = line
        words = {"Host": self.host, "Accept": "text/html", **headers}
        if body or method != "GET":
            words |= {"Content-Length": str(len(body)), "Content-Type": "application/json"}
        head = "".join(f"{name.replace('_', '-')}: {value}\r\n" for name, value in words.items())
        writer.write(f"{method} {path} HTTP/1.1\r\n{head}\r\n".encode() + body)
        await writer.drain()
        first, *rest = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
        found = {k.lower(): v.strip() for k, _, v in (one.partition(":") for one in rest if one)}
        if "content-length" in found:
            text = await reader.readexactly(int(found["content-length"]))
        elif "chunked" in found.get("transfer-encoding", ""):
            text = b""
            while size := int((await reader.readline()).split(b";")[0], 16):
                text += (await reader.readexactly(size + 2))[:-2]
            await reader.readline()
        else:
            text = b""
        if found.get("connection", "").lower() == "close":
            writer.close()
        else:
            self._free.append(line)
        return Reply(int(first.split(" ")[1]), found, text)

    def close(self) -> None:
        for _, writer in self._free:
            writer.close()


@dataclass
class Step:
    """What one step has shown."""

    wanted: float
    times: list[float] = field(default_factory=list)
    good: int = 0
    line: int = 0  # had to wait in line
    busy: int = 0  # "this store is very busy"
    wrong: int = 0
    why: set[str] = field(default_factory=set)  # what was wrong
    took: float = 0.0

    @property
    def all(self) -> int:
        return self.good + self.line + self.busy + self.wrong

    def within(self, share: float) -> float:
        times = sorted(self.times)
        return times[min(len(times) - 1, int(len(times) * share))] if times else 0.0

    @property
    def held(self) -> bool:
        """Nobody was sent away, the pages were fast, and as many came as should."""
        bad = self.all - self.good
        came = self.good / self.took >= 0.9 * self.wanted if self.took else False
        return bad <= WRONG * max(self.all, 1) and self.within(0.95) <= SLOW and came


def somebody() -> str:
    """Each person has an address of their own. These belong to nobody that we reach."""
    return f"41.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"


def next_page(products: list[str]) -> str:
    """What people open: mostly products, and now and then a search that nobody did before."""
    dice = random.random()
    if dice < 0.3:
        return "/"
    if dice < 0.5:
        return "/products"
    if dice < 0.95 and products:
        return random.choice(products)
    return f"/search/word{random.randint(1, 100_000)}"  # where the search box leads to


async def view(lines: Lines, path: str, step: Step) -> None:
    began = time.perf_counter()
    try:
        async with asyncio.timeout(30):
            page = await lines.ask(path, X_Forwarded_For=somebody(), Sec_Fetch_Dest="document")
    except (OSError, TimeoutError, asyncio.IncompleteReadError) as problem:
        step.wrong += 1
        step.why.add(type(problem).__name__)
        return
    step.times.append(time.perf_counter() - began)
    if page.status == 200:
        step.good += 1
    elif page.status == 503 and "retry-after" in page.headers:
        step.line += 1
    elif page.status == 429:
        step.busy += 1
    else:
        step.wrong += 1
        step.why.add(str(page.status))


async def one_step(lines: Lines, products: list[str], wanted: float, lasts: float) -> Step:
    """People come whether or not the pages are fast, as in real life."""
    step, people = Step(wanted), set()
    began = time.perf_counter()
    for number in range(int(wanted * lasts)):
        wait = began + number / wanted - time.perf_counter()
        if wait > 0:
            await asyncio.sleep(wait)
        elif number % 50 == 0:
            await asyncio.sleep(0)
        person = asyncio.create_task(view(lines, next_page(products), step))
        people.add(person)
        person.add_done_callback(people.discard)
    if people:
        await asyncio.wait(people)
    step.took = time.perf_counter() - began
    return step


async def neighbor(lines: Lines, products: list[str], until: asyncio.Event) -> Step:
    """Somebody who looks at the other store, twice a second."""
    step = Step(2)
    while not until.is_set():
        await view(lines, next_page(products), step)
        await asyncio.sleep(0.5)
    return step


async def products_of(lines: Lines) -> list[str]:
    page = await lines.ask("/products", X_Forwarded_For=somebody())
    if page.status != 200:
        raise Refused(f"The store does not open: {page.status}")
    return sorted(set(LINK.findall(page.body.decode())))


async def measure(
    address: str, other: str | None, steps: tuple[float, ...] = STEPS, lasts: float = LASTS,
    say: Any = print,
) -> dict[str, Any]:  # fmt: skip
    lines = Lines(address)
    for one in filter(None, (address, other)):
        there = Lines(one)
        check(one, json.loads((await there.ask("/_health")).body))
        there.close()
    products = await products_of(lines)
    found: dict[str, Any] = {"steps": [], "most": 0.0}
    quiet = Lines(other) if other else None
    if quiet:
        its = await products_of(quiet)
        stop = asyncio.Event()
        alone = asyncio.create_task(neighbor(quiet, its, stop))
        await asyncio.sleep(lasts)
        stop.set()
        found["neighbor_alone"] = (await alone).within(0.5)
    for wanted in steps:
        stop = asyncio.Event()
        watching = asyncio.create_task(neighbor(quiet, its, stop)) if quiet else None
        step = await one_step(lines, products, wanted, lasts)
        stop.set()
        row = {
            "wanted": wanted, "came": round(step.good / step.took, 1), "held": step.held,
            "middle_ms": round(step.within(0.5) * 1000), "p95_ms": round(step.within(0.95) * 1000),
            "line": step.line, "busy": step.busy, "wrong": step.wrong,
            "why": sorted(step.why),
        }  # fmt: skip
        if watching:
            beside = await watching
            row["neighbor_ms"] = round(beside.within(0.5) * 1000)
            row["neighbor_bad"] = beside.all - beside.good
        found["steps"].append(row)
        say(json.dumps(row), flush=True)
        if not step.held:
            break
        found["most"] = row["came"]
    lines.close()
    return found


def main() -> int:
    asked = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    asked.add_argument("address", help="the address of a store in a test copy")
    asked.add_argument("--neighbor", help="another store on the same server")
    given = asked.parse_args()
    try:
        found = asyncio.run(measure(given.address, given.neighbor))
    except Refused as problem:
        print(f"Refused: {problem}")
        return 2
    print(
        f"Page views a second that went well: {found['most']}. A minute: {found['most'] * 60:.0f}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
