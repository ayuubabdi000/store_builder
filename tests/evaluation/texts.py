"""Scores plans, brands, and product texts made from one text each (T811 of specs/009-less-typing).

Needs a throwaway database, as the API tests do (TEST_MONGODB_URI and so on). From apps/api:
    uv run python ../../tests/evaluation/texts.py pretend
    uv run python ../../tests/evaluation/texts.py real         # uses the text service from .env
    uv run python ../../tests/evaluation/texts.py real 2 5     # only the second and the fifth text
Code checks what can be counted. A person reads the sheet that it writes, and says what is good.
Every business is invented. Products come from the pretend marketplace, so a real search costs
nothing, but the results say little about real suppliers.
"""

import asyncio
import logging
import re
import sys
import time
from collections import Counter
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from fastapi.testclient import TestClient
from pydantic import SecretStr

from migrations.run import migrate
from store_builder.app import create_app
from store_builder.core.config import Settings
from store_builder.core.database import JobQueueData, connect, open_checkpoints
from store_builder.jobs.worker import Worker
from store_builder.marketplace.catalog import avoided_words
from store_builder.models_gateway.providers import open_coding_model
from store_builder.models_gateway.stand_in import StandInModel
from tests.conftest import ADMIN_URI, APP_URI, NAME, ORIGIN
from tests.shop import Shop

MOST_SECONDS = 120  # for the brand and the products (NFR-013 of 001)
PHONE = re.compile(r"\+?\d[\d ()-]{7,}\d")


@dataclass(frozen=True)
class Text:
    says: str
    sells: str  # words of which the categories must have one
    country: str = "Somalia"
    language: str = "English"


TEXTS = [
    Text("I sell handmade bags for women in Mogadishu.", r"bag|purse|tote|clutch"),
    Text("I want to sell baby clothes", r"baby|infant|romper|cloth"),
    Text("We make beeswax candles at home and want to sell them as gifts.", r"candle|gift"),
    Text("Phone covers, chargers and earphones for students, cheap and good.",
         r"phone|charg|ear|case|cover|cable"),
    Text("A shop for coffee and coffee pots in Nairobi, Kenya. My customers are young families.",
         r"coffee|pot|brew", country="Kenya"),
    Text("Waxaan iibiyaa dharka haweenka iyo garbasaarrada Hargeysa.",
         r"dress|scarf|shawl|cloth|dhar|garbasaar|women", language="Somali|English"),
    Text("Football shoes and shirts for boys who play in the evening. Parents pay, so not too "
         "expensive.", r"shoe|boot|shirt|jersey|football"),
    Text("Natural soap and hair oil without strong smells, for people with sensitive skin.",
         r"soap|oil|hair|skin"),
    Text("Solar lamps for homes that lose power at night, also for small shops.",
         r"solar|lamp|light|lantern"),
    Text("Wooden toys that last long. No plastic. I also want to sell to kindergartens in Ethiopia.",
         r"toy|wood|puzzle|block", country="Ethiopia|Somalia"),
]  # fmt: skip


@dataclass
class Score:
    text: Text
    failed: str = ""
    problems: list[str] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)
    brand: dict[str, Any] = field(default_factory=dict)
    products: list[dict[str, Any]] = field(default_factory=list)
    plan_seconds: float = 0.0
    rest_seconds: float = 0.0
    agents: Counter[tuple[str, str]] = field(default_factory=Counter)


@asynccontextmanager
async def pretend(_: Settings) -> AsyncIterator[StandInModel]:
    yield StandInModel()


def one(shop: Shop, model: Any, text: Text) -> Score:
    score = Score(text)

    def work() -> tuple[dict[str, Any], float]:
        began = time.monotonic()
        normal = lambda attempt: 2.0 * 3 ** (attempt - 1)  # noqa: E731
        services = replace(shop.services(model), retry_delay=normal)
        shop.call(Worker(JobQueueData(shop.db), services=services).run_next)
        return shop.job(), time.monotonic() - began

    idea = {"description": text.says, "category": "", "target_customers": "", "business_name": "",
            "style": "", "currency": "USD"}  # fmt: skip
    assert shop.client.put(f"{shop.path}/brief", json=idea).status_code == 200
    shop.submit()
    shop.start()
    job, score.plan_seconds = work()
    if job["waiting_for"] == "answer_questions":
        score.problems.append(f"asked a question: {job['questions']}")
        shop.post(f"jobs/{job['id']}/answers", {"answers": [""]})
        job, more = work()
        score.plan_seconds += more
    if job["waiting_for"] == "confirm_business":
        score.summary = shop.summary() or {}
        shop.post("brief/summary/confirm", {"revision": score.summary["revision"]})
        job, score.rest_seconds = work()
    if job["status"] != "succeeded":
        score.failed = job["error"]["code"] if job["error"] else job["status"]
    else:
        score.brand, score.products = shop.brand(), shop.catalog()["products"]
        score.problems += problems_of(score)
    [record] = shop.records("jobs", {"requested_by": owner_of(shop)})
    for agent, used in record.get("usage", {}).get("agents", {}).items():
        score.agents.update({(agent, name): number for name, number in used.items()})
    return score


def owner_of(shop: Shop) -> Any:
    [space] = shop.records("workspaces", {"_id": space_id(shop)})
    return space["owner_id"]


def space_id(shop: Shop) -> Any:
    return UUID(shop.path.rsplit("/", 1)[1])


def problems_of(score: Score) -> list[str]:
    """What code can judge. Whether it is any good is for a person."""
    text, identity, plan = score.text, score.summary["identity"], score.summary["plan"]
    found = []

    def need(good: Any, problem: str) -> None:
        if not good:
            found.append(problem)

    def says(pattern: str, value: str) -> bool:
        return bool(re.search(pattern, value, re.IGNORECASE))

    kinds = " ".join(f"{one['name']} {' '.join(one['search_terms'])}" for one in plan["categories"])
    need(says(text.country, f"{identity['market']} {score.summary['commerce']['delivery_area']}"),
         f"country is {identity['market']}")  # fmt: skip
    need(says(text.language, identity["language"]), f"language is {identity['language']}")
    need(says(text.sells, kinds), f"categories do not fit: {kinds[:120]}")
    need(identity["name"], "no name suggested")
    need(score.summary["assumptions"], "no guess is named")
    need(plan["currency"] == "USD", f"currency is {plan['currency']}")
    dear = [one["name"] for one in plan["categories"] if one["price_high_minor"] > 50_000]
    need(not dear, f"prices above 500: {dear}")
    written = f"{identity} {score.brand['description']} {score.brand['tagline']}"
    need(not PHONE.search(written), "a phone number was made up")
    need(len(score.products) >= 6, f"only {len(score.products)} products")
    avoid = score.brand["voice"]["avoid"]
    for product in score.products:
        words = avoided_words(f"{product['name']} {product['description']}", avoid)
        need(not words, f"{product['name']} has {words}")
        need(len(product["description"]) >= 20, f"{product['name']} has hardly a text")
    names = Counter(one["name"].casefold() for one in score.products)
    need(max(names.values(), default=1) == 1, "two products have the same name")
    need(score.rest_seconds <= MOST_SECONDS, f"brand and products took {score.rest_seconds:.0f} s")
    return found


def sheet(scores: list[Score], service: str) -> str:
    """For a person to read, with a place to say what is good."""
    good = [one for one in scores if not one.failed and not one.problems]
    times = sorted(one.rest_seconds for one in scores if not one.failed)
    total: Counter[tuple[str, str]] = Counter()
    for one in scores:
        total.update(one.agents)
    lines = [
        "# Plans, Brands, and Products from One Text",
        "",
        f"**Date**: {datetime.now(UTC):%Y-%m-%d} | **Text service**: `{service}` | "
        "**Marketplace**: pretended",
        "",
        f"- Without a problem that code can find: **{len(good)} of {len(scores)}** (wanted: 9 of 10)",
        f"- Brand and products, slowest: **{times[-1] if times else 0:.0f} seconds** "
        f"(at most {MOST_SECONDS})",
        "",
        "| Agent | Answers | Asked again | Tokens | Seconds for one |",
        "|-------|---------|-------------|--------|-----------------|",
    ]
    for agent in sorted({agent for agent, _ in total}):
        use = {name: total[agent, name] for name in ("answers", "again", "input", "output", "tenths")}
        lines.append(
            f"| {agent} | {use['answers']} | {use['again']} | {use['input'] + use['output']:,} | "
            f"{use['tenths'] / use['answers'] / 10:.1f} |"
        )
    lines += ["", "Write **yes** or **no** behind each “Good?”. A plan is good if you would accept it",
              "with at most two changes."]  # fmt: skip
    for number, one in enumerate(scores, start=1):
        lines += ["", f"## {number}. {one.text.says}", ""]
        if one.failed:
            lines.append(f"**Failed**: {one.failed}")
            continue
        identity, plan = one.summary["identity"], one.summary["plan"]
        kinds = "; ".join(
            f"{kind['name']} ({kind['count']}, {kind['price_low_minor'] / 100:g} to "
            f"{kind['price_high_minor'] / 100:g} {plan['currency']})"
            for kind in plan["categories"]
        )
        lines += [
            f"- **Name**: {identity['name']}. **Country**: {identity['market']}",
            f"- **Customers**: {identity['customers']}",
            f"- **Products to find**: {kinds}",
            f"- **Brand**: {one.brand['name']}, “{one.brand['tagline']}”. {one.brand['description']}",
            f"- **Tone**: {one.brand['voice']['tone']}",
        ]
        lines += [f"- *{item['name']}*: {item['description']}" for item in one.products[:3]]
        lines += [f"- **Problem**: {problem}" for problem in one.problems]
        lines += ["", "Good plan?  \nGood brand?  \nGood texts?  "]
    return "\n".join(lines) + "\n"


async def prepare() -> None:
    database = connect(ADMIN_URI)
    await database.drop_database(NAME)
    await migrate(database[NAME])
    await database.close()


def main() -> None:
    how, wanted = sys.argv[1], [int(number) for number in sys.argv[2:]]
    if how not in ("real", "pretend"):
        raise SystemExit("Say real or pretend.")
    logging.disable(logging.INFO)  # problems are still shown
    texts = [TEXTS[number - 1] for number in wanted] or TEXTS
    asyncio.run(prepare())
    settings = Settings(
        _env_file=None, app_env="test", mongodb_uri=SecretStr(APP_URI), mongodb_database=NAME,
        workspace_origin=ORIGIN,
    )  # fmt: skip
    chosen: Callable[[Settings], Any] = open_coding_model if how == "real" else pretend
    mine = Settings() if how == "real" else settings
    service = mine.coding_model_name or mine.coding_model_provider
    scores: list[Score] = []
    folder = ROOT / "docs" / "scores"
    folder.mkdir(exist_ok=True)
    file = folder / f"{how}-{datetime.now(UTC):%Y-%m-%d-%H%M}.md"
    with (
        open_checkpoints(APP_URI, NAME) as checkpoints,
        TestClient(create_app(settings), headers={"Origin": ORIGIN}) as client,
    ):
        assert client.portal
        with client.portal.wrap_async_context_manager(chosen(mine)) as model:
            for number, text in enumerate(texts, start=1):
                client.cookies.clear()
                try:
                    email = f"score-{time.time_ns()}@example.com"
                    score = one(Shop(client.app, client, checkpoints, email), model, text)
                except Exception as problem:  # the others are still worth their tokens
                    score = Score(text, failed=f"{type(problem).__name__}: {problem}"[:300])
                scores.append(score)
                file.write_text(sheet(scores, service), encoding="utf-8")  # after each one
                said = score.failed or "; ".join(score.problems) or "good"
                print(f"{number}: {score.plan_seconds:.0f} + {score.rest_seconds:.0f} s, {said}",
                      flush=True)  # fmt: skip
                if how == "real" and number == 1 and score.failed:
                    print("The first text failed, so no more tokens are used.", flush=True)
                    break
    print(f"written: {file.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
