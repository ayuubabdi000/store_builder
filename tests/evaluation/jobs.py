"""Measures jobs from start to end: publishing (NFR-011, NFR-013), and brand with catalog (NFR-013).

Needs a throwaway database, as the API tests do (TEST_MONGODB_URI and so on). From apps/api:
    uv run python ../../tests/evaluation/jobs.py publish 20
    uv run python ../../tests/evaluation/jobs.py generate 20
"publish" builds and starts real stores in sandboxes, with the program that shows them. "generate"
uses the text service from .env, with an invented business and recorded marketplace results.
"""

import asyncio
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "api"))

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr

from migrations.run import migrate
from store_builder.app import create_app
from store_builder.core.config import Settings
from store_builder.core.database import HostedData, JobQueueData, connect, open_checkpoints
from store_builder.deployments.server import ServerPublisher
from store_builder.jobs.worker import Worker
from store_builder.models_gateway.providers import open_coding_model
from store_builder.models_gateway.stand_in import StandInModel
from store_builder.sandbox.provider import open_sandboxes
from tests.conftest import ADMIN_URI, APP_URI, NAME, ORIGIN
from tests.integration.test_recovery import approved, confirm, start_edit
from tests.shop import Shop

PORT = 8203
SHOPS = f"http://shops.localhost:{PORT}"


def report(name: str, times: list[float], failed: int, target: float) -> None:
    times.sort()
    p90 = times[-(-len(times) * 9 // 10) - 1] if times else 0.0
    print(
        f"{name}: {len(times)} of {len(times) + failed} succeeded, middle "
        f"{times[len(times) // 2] if times else 0:.0f} s, 90% within {p90:.0f} s (target {target:.0f} s), "
        f"slowest {times[-1] if times else 0:.0f} s",
        flush=True,
    )


def publishing(app: Any, client: TestClient, checkpoints: Any, count: int) -> None:
    settings: Settings = app.state.settings
    shop = Shop(app, client, checkpoints, f"measure-{time.time_ns()}@example.com")
    shop.sandboxes = open_sandboxes(settings)
    shop.publisher = ServerPublisher(HostedData(shop.db), settings)
    approved(shop)
    shop.post("jobs", {"kind": "build_store"})
    assert shop.work(StandInModel())["status"] == "succeeded", shop.job()
    start_edit(shop)
    assert shop.work(StandInModel())["status"] == "succeeded", shop.job()
    change = client.get(f"{shop.path}/changes").json()[0]
    assert shop.post(f"changes/{change['id']}/accept").status_code == 200
    versions = [one["id"] for one in client.get(f"{shop.path}/versions").json()]
    times, failed = [], 0
    for number in range(count):  # each one replaces the other version
        started = time.monotonic()
        assert shop.post(f"versions/{versions[number % 2]}/deploy").status_code == 202
        model = StandInModel()
        services = replace(shop.services(model), publish_pause=4.0)
        shop.call(Worker(JobQueueData(shop.db), services=services).run_next)
        job, took = shop.job(), time.monotonic() - started
        works = job["status"] == "succeeded"
        if works:
            url = client.get(f"{shop.path}/deployments").json()["url"]
            page = httpx.get(f"http://127.0.0.1:{PORT}/", headers={"host": url.partition("://")[2]})
            works = page.status_code == 200
        times += [took] if works else []
        failed += not works
        print(f"{number + 1}: {'published' if works else job['error']} in {took:.0f} s", flush=True)
    report("publishing", times, failed, 300)


def generating(app: Any, client: TestClient, checkpoints: Any, count: int) -> None:
    times, failed = [], 0
    with client.portal.wrap_async_context_manager(open_coding_model(Settings())) as model:  # type: ignore[union-attr]
        for number in range(count):
            client.cookies.clear()
            shop = Shop(app, client, checkpoints, f"measure-{time.time_ns()}@example.com")
            confirm(shop)
            started = time.monotonic()
            normal = lambda attempt: 2.0 * 3 ** (attempt - 1)  # noqa: E731
            services = replace(shop.services(model), retry_delay=normal)
            shop.call(Worker(JobQueueData(shop.db), services=services).run_next)
            job, took = shop.job(), time.monotonic() - started
            works = job["status"] == "succeeded"
            times += [took] if works else []
            failed += not works
            made = len(shop.catalog()["products"]) if works else job["error"]
            print(f"{number + 1}: {'made' if works else 'FAILED'} in {took:.0f} s, {made}", flush=True)
    report("brand and catalog", times, failed, 120)


async def prepare() -> None:
    database = connect(ADMIN_URI)
    await database.drop_database(NAME)
    await migrate(database[NAME])
    await database.close()


def main() -> None:
    what, count = sys.argv[1], int(sys.argv[2])
    asyncio.run(prepare())
    settings = Settings(
        _env_file=None, app_env="test", mongodb_uri=SecretStr(APP_URI), mongodb_database=NAME,
        workspace_origin=ORIGIN, deployment_provider="server", shops_origin=SHOPS,
        shops_address=f"http://127.0.0.1:{PORT}",
    )  # fmt: skip
    app = create_app(settings)
    names = {
        "APP_ENV": "test", "MONGODB_URI": APP_URI, "MONGODB_DATABASE": NAME,
        "SHOPS_ORIGIN": SHOPS, "DEPLOYMENT_PROVIDER": "server",
    }  # fmt: skip
    command = [sys.executable, "-m", "uvicorn", "store_builder.deployments.gateway:create_shops",
               "--factory", "--port", str(PORT), "--log-level", "warning"]  # fmt: skip
    quiet = subprocess.DEVNULL
    shops = subprocess.Popen(command, env={**os.environ, **names}, stdout=quiet, stderr=quiet)
    try:
        with (
            open_checkpoints(APP_URI, NAME) as checkpoints,
            TestClient(app, headers={"Origin": ORIGIN}) as client,
        ):
            {"publish": publishing, "generate": generating}[what](app, client, checkpoints, count)
    finally:
        shops.terminate()
        shops.wait()


if __name__ == "__main__":
    main()
