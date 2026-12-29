"""Scores the Design and Code agents on example stores and edits (T085, FR-025, FR-049).

Run it after changing a model or a prompt. From apps/api, with a text model in .env and the
sandbox image built:
    uv run python ../../tests/evaluation/run.py RESULTS_FOLDER [names of stores and edits]
It uses the same agents, rules, and sandbox as the worker, but no database. Nothing in it is real:
the stores, products, and requests are invented, because a text service may keep what it is sent.
"""

import asyncio
import json
import logging
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from langgraph.checkpoint.memory import InMemorySaver

from store_builder.agents import edit_steps
from store_builder.commerce.versions import CONFIG_FILE, build_source, latest_commit, source
from store_builder.core.config import Settings
from store_builder.jobs.queue import JobFailed
from store_builder.jobs.services import Services
from store_builder.marketplace.fake import FakeSearch
from store_builder.models_gateway.providers import open_coding_model
from store_builder.sandbox.provider import open_sandboxes

EXAMPLES = json.loads((Path(__file__).parent / "examples.json").read_text(encoding="utf-8"))
FIRST = "candles"  # the store that the edits are tried on
AT_ONCE = 4
GOAL = 8  # of 10 edits (plan.md)
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def example(name: str, standard: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list]:
    """The settings, brand, and products of one invented store."""
    made = EXAMPLES["stores"][name]
    brand, kinds = made["brand"], made["categories"]
    products = [
        {
            "_id": uuid5(NAMESPACE_URL, title),
            "slug": title.lower().replace(",", "").replace(" ", "-"),
            "name": title,
            "description": f"{title}, made with care. It lasts for years of normal use.",
            "price_minor": 1500 + index * 350,
            "currency": made["currency"],
            "category": kinds[index * len(kinds) // len(made["products"])],
            "image": {"kind": "placeholder", "ref": "general"},
            "attributes": [{"name": "Made by", "value": "Hand"}],
            "options": [],
            "variants": [],
            "availability": "available",
        }
        for index, title in enumerate(made["products"])
    ]
    collections = [
        {"slug": k.lower().replace(" ", "-"), "name": k, "intro": "", "category": k, "product_ids": []}
        for k in kinds
    ]

    def section(kind: str, heading: str, text: str = "", ids: list[str] | None = None) -> dict:
        return {"type": kind, "heading": heading, "text": text, "product_ids": ids or [], "image": None}

    settings = {
        **standard,
        "brand": {k: brand[k] for k in ("name", "tagline", "description", "colors", "font")},
        "navigation": [
            standard["navigation"][0],
            *({"label": c["name"], "page": "collection", "collection": c["slug"]} for c in collections),
            standard["navigation"][1],
        ],
        "collections": collections,
        "home": [
            section("hero", brand["tagline"], brand["description"]),
            section("featured", "Favorites", ids=[str(p["_id"]) for p in products[:4]]),
            section("collections", "Collections"),
            section("about", f"About {brand['name']}", brand["description"]),
        ],
        "pages": {**standard["pages"], "about_heading": f"About {brand['name']}", "about_text": brand["description"]},
        "commerce": {**standard["commerce"], "currency": made["currency"]},
        "footer": brand["tagline"],
    }  # fmt: skip
    details = {"style_words": brand["style_words"]}
    return settings, {**brand, "details": details}, products


class Store:
    """Answers like the database would, for one example store."""

    def __init__(self, brand: dict[str, Any], products: list[dict[str, Any]]) -> None:
        self.brand, self.products, self.events = brand, products, []

    async def about(self) -> dict[str, Any]:
        return {"public_id": "example"}

    async def find_one(self, collection: str, wanted: dict[str, Any]) -> Any:
        if collection == "brand_profiles":
            return self.brand
        return next((p for p in self.products if p["slug"] == wanted.get("slug")), None)

    async def find(self, *_: Any, **__: Any) -> list[dict[str, Any]]:
        return self.products

    async def insert(self, _: str, event: dict[str, Any]) -> None:
        self.events.append(event)


class Job:
    """The part of a job that the agents use. It remembers what they did."""

    def __init__(self, name: str, store: Store, services: Services) -> None:
        self.id = uuid5(NAMESPACE_URL, name)
        self.store, self.services = store, services
        self.log_fields = {"example": name}
        self.usage = {"input_tokens": 0, "output_tokens": 0}
        self.result: dict[str, Any] = {}

    def event(self, kind: str, /, **details: Any) -> dict[str, Any]:
        return {"type": kind, "details": details}

    @asynccontextmanager
    async def step(self, _: str) -> AsyncIterator[None]:
        yield

    async def add_usage(self, _: str, input_tokens: int, output_tokens: int, *__: Any) -> None:
        self.usage["input_tokens"] += input_tokens
        self.usage["output_tokens"] += output_tokens

    async def save(self, _: str, __: Any, change: dict[str, Any]) -> None:
        self.result |= change["$set"]

    async def save_together(self, *_: Any) -> None:
        pass


class OneAtATime:
    """Sandboxes that wait for each other, because a small computer has memory for only one."""

    def __init__(self, sandboxes: Any) -> None:
        self._sandboxes, self._turn = sandboxes, asyncio.Lock()

    @asynccontextmanager
    async def open(self, program: Any) -> AsyncIterator[Any]:
        async with self._turn, self._sandboxes.open(program) as box:
            yield box


async def one(name: str, model: Any, sandboxes: Any, commit: str, folder: Path) -> dict[str, Any]:
    request = (EXAMPLES["edits"] | EXAMPLES["later"] | EXAMPLES["protected"]).get(name, "")
    shop = FIRST if request else name
    standard = json.loads((await source(commit))[CONFIG_FILE])
    settings, brand, products = example(shop, standard)
    files = await build_source(commit, settings, "")
    limit = Settings().design_usage_limit
    services = Services(
        model, InMemorySaver(), FakeSearch(), design_usage_limit=limit, sandboxes=sandboxes
    )
    job: Any = Job(name, Store(brand, products), services)
    record = {"storefront_commit": commit, "design": None, "request": request}
    started, problem = time.monotonic(), None
    try:
        asked = await edit_steps._make(job, record, {"settings": settings}, files, None)
        if asked:
            # The owner is not here, so the agent decides.
            await edit_steps._make(job, record, {"settings": settings}, files, "")
    except JobFailed as failure:
        problem = failure.code
        job.result.setdefault("status", "failed")
    status = job.result.get("status", "failed")
    tries = [e["details"] for e in job.store.events if e["type"] == "agent.attempt"]
    score = {
        "name": name,
        "request": request or "(a design for a new store)",
        "status": status,
        "right": status in ("refused", "no_change") if name in EXAMPLES["protected"] else status == "ready",
        "problem": problem,
        "summary": job.result.get("summary", ""),
        "notes": job.result.get("notes", []),
        "tries": [f"{t['agent']}: {t['result']} {' '.join(t['problems'])}".strip() for t in tries],
        "seconds": round(time.monotonic() - started),
        **job.usage,
    }  # fmt: skip
    (folder / f"{name}.json").write_text(json.dumps(score, indent=1), encoding="utf-8")
    if status == "ready":
        (folder / f"{name}.diff").write_text(job.result["diff"], encoding="utf-8", newline="\n")
        (folder / f"{name}.patch").write_text(job.result["patch"], encoding="utf-8", newline="\n")
    print(f"{'right' if score['right'] else 'WRONG'} {name}: {status}, {len(tries)} answers, "
          f"{score['seconds']} s. {score['summary']}", flush=True)  # fmt: skip
    return score


async def main() -> None:
    # Shows why the service did not answer.
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger().handlers[0].setFormatter(
        logging.Formatter("%(asctime)s %(message)s %(example)s: %(reason)s", defaults={"example": "", "reason": ""})
    )
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    names = sys.argv[2:] or [n for group in EXAMPLES.values() for n in group]
    settings = Settings()
    sandboxes, commit = OneAtATime(open_sandboxes(settings)), await latest_commit()
    # Few at once, because waiting for the service's limit for each minute counts as time.
    turn = asyncio.Semaphore(AT_ONCE)
    async with open_coding_model(settings) as model:

        async def score(name: str) -> dict[str, Any]:
            async with turn:
                return await one(name, model, sandboxes, commit, folder)

        scores = await asyncio.gather(*(score(name) for name in names))
    for group, goal in (("stores", 0), ("edits", GOAL), ("later", 0), ("protected", len(EXAMPLES["protected"]))):
        mine = [s for s in scores if s["name"] in EXAMPLES[group]]
        if mine:
            right = sum(s["right"] for s in mine)
            print(f"{group}: {right} of {len(mine)}" + (f" (goal: {goal})" if goal else ""))
    print("tokens:", sum(s["input_tokens"] + s["output_tokens"] for s in scores))


if __name__ == "__main__":
    asyncio.run(main())
