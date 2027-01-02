"""Measures on this computer: today's way, and with TRAFFIC on (015, T1015).

Two invented stores are really built and really run in their boxes. Needs Docker, the image of the
sandbox, and a throwaway database, as tests/evaluation/jobs.py does. From apps/api:

    .venv/Scripts/python ../../tests/load/here.py

The people who visit are on the same computer, so the numbers are lower than on a server of its own.
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent), str(HERE.parents[2] / "apps" / "api")]

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from run import Lines, Step, measure, one_step, products_of, somebody  # noqa: E402

from migrations.run import migrate  # noqa: E402
from store_builder.app import create_app  # noqa: E402
from store_builder.core.config import Settings  # noqa: E402
from store_builder.core.database import (  # noqa: E402
    HostedData,
    JobQueueData,
    connect,
    open_checkpoints,
)
from store_builder.deployments.server import ServerPublisher  # noqa: E402
from store_builder.jobs.worker import Worker  # noqa: E402
from store_builder.models_gateway.stand_in import StandInModel  # noqa: E402
from store_builder.sandbox.provider import open_sandboxes  # noqa: E402
from tests.conftest import ADMIN_URI, APP_URI, NAME, ORIGIN  # noqa: E402
from tests.integration.test_recovery import approved  # noqa: E402
from tests.shop import Shop  # noqa: E402

PORT = 8203
AT = f"http://127.0.0.1:{PORT}"
SHOPS = f"http://shops.localhost:{PORT}"
ENV = {
    "APP_ENV": "test", "MONGODB_URI": APP_URI, "MONGODB_DATABASE": NAME, "SHOPS_ORIGIN": SHOPS,
    "DEPLOYMENT_PROVIDER": "server",
}  # fmt: skip
START = (
    "import uvicorn, store_builder.deployments.gateway as g\n"
    "{change}uvicorn.run(g.create_shops, factory=True, port={port}, log_level='warning')"
)
# Today's way stops at 3,000 requests a minute. Without that wall, one sees what it could do.
WAYS = {
    "off": ("off", ""),
    "off, without its wall": ("off", "g.MOST_PER_STORE = 10**9\n"),
    "on": ("on", ""),
}


class Program:
    """The program that shows stores, as a program of its own."""

    def __init__(self, way: str) -> None:
        traffic, change = WAYS[way]
        code = START.format(change=change, port=PORT)
        quiet = subprocess.DEVNULL
        env = {**os.environ, **ENV, "TRAFFIC": traffic}
        self._it = subprocess.Popen(
            [sys.executable, "-c", code], env=env, stdout=quiet, stderr=quiet
        )

    def wait_for(self, *hosts: str) -> None:
        for host in hosts:
            for _ in range(240):
                try:
                    if httpx.get(f"{AT}/", headers={"host": host}, timeout=30).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(1)
            else:
                raise SystemExit(f"{host} did not open")

    def end(self) -> None:
        self._it.terminate()
        self._it.wait()


def publish(app: Any, client: TestClient, checkpoints: Any, name: str) -> tuple[str, list[Any]]:
    """An invented store that is really built. Returns its address and its products."""
    settings: Settings = app.state.settings
    client.cookies.clear()
    shop = Shop(app, client, checkpoints, f"{name}-{time.time_ns()}@example.com")
    shop.sandboxes = open_sandboxes(settings)
    shop.publisher = ServerPublisher(HostedData(shop.db), settings)
    approved(shop)
    shop.post("jobs", {"kind": "build_store"})
    assert shop.work(StandInModel())["status"] == "succeeded", shop.job()
    version = client.get(f"{shop.path}/versions").json()[0]["id"]
    assert shop.post(f"versions/{version}/deploy").status_code == 202
    services = replace(shop.services(StandInModel()), publish_pause=4.0)
    shop.call(Worker(JobQueueData(shop.db), services=services).run_next)
    assert shop.job()["status"] == "succeeded", shop.job()
    url = client.get(f"{shop.path}/deployments").json()["url"]
    plain = [one for one in shop.catalog()["products"] if not one["variants"]]
    return url, plain


async def orders_in_between(address: str, products: list[Any], count: int, pages: float) -> dict:
    """People who order while many others look."""
    lines, buyers = Lines(address), Lines(address)
    opened = await products_of(lines)
    rush = asyncio.create_task(one_step(lines, opened, pages, 8.0))
    await asyncio.sleep(1)
    price, times = products[0]["price_minor"], []

    async def one(number: int) -> str:
        began = time.perf_counter()
        who = {"X_Forwarded_For": somebody(), "Origin": buyers.origin}
        wish = {"product_id": products[0]["id"], "variant_id": None, "quantity": 1}
        put = await buyers.ask("/shop-api/cart/items", "PUT", json.dumps(wish).encode(), **who)
        who["Cookie"] = put.headers["set-cookie"].partition(";")[0]
        seen = json.loads((await buyers.ask("/shop-api/cart", **who)).body)
        body = {
            "name": "Asha",
            "email": f"a{number}@example.com",
            "price_check": seen["price_check"],
        }
        sent = await buyers.ask("/shop-api/orders", "POST", json.dumps(body).encode(), **who)
        times.append(time.perf_counter() - began)
        if sent.status != 201:
            return f"{sent.status}"
        return "good" if json.loads(sent.body)["total_minor"] == price else "wrong price"

    found = await asyncio.gather(*(one(n) for n in range(count)), return_exceptions=True)
    step: Step = await rush
    said = [str(one) for one in found]
    return {
        "orders": {word: said.count(word) for word in set(said)},
        "slowest_order_ms": round(max(times, default=0) * 1000),
        "pages_meanwhile": step.good,
    }


async def prepare() -> None:
    database = connect(ADMIN_URI)
    await database.drop_database(NAME)
    await migrate(database[NAME])
    await database.close()


def main() -> None:
    asyncio.run(prepare())
    settings = Settings(
        _env_file=None, app_env="test", mongodb_uri=SecretStr(APP_URI), mongodb_database=NAME,
        workspace_origin=ORIGIN, deployment_provider="server", shops_origin=SHOPS, shops_address=AT,
    )  # fmt: skip
    app, program = create_app(settings), Program("off")
    try:
        with (
            open_checkpoints(APP_URI, NAME) as checkpoints,
            TestClient(app, headers={"Origin": ORIGIN}) as client,
        ):
            busy, products = publish(app, client, checkpoints, "busy")
            quiet, _ = publish(app, client, checkpoints, "quiet")
        print("two stores are online", flush=True)
        logging.disable(logging.INFO)
        hosts = [one.partition("://")[2] for one in (busy, quiet)]
        for way in [*WAYS, *WAYS]:  # twice, because one look can be chance
            program.end()
            program = Program(way)
            program.wait_for(*hosts)
            print(f"== {way}", flush=True)
            found = asyncio.run(measure(busy, quiet))
            print(json.dumps({k: v for k, v in found.items() if k != "steps"}), flush=True)
            if way == "off":
                continue
            time.sleep(3)
            # 45 of them, because a store takes 30 orders a minute without the switch.
            sold = asyncio.run(orders_in_between(busy, products, 45, max(found["most"] * 0.7, 2)))
            print(json.dumps(sold), flush=True)
    finally:
        program.end()


if __name__ == "__main__":
    main()
