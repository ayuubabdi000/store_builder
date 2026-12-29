"""An owner with a brief, and a worker, for tests of the whole workflow."""

import os
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import AnswerData, JobQueueData
from store_builder.deployments.fake import FakePublisher
from store_builder.images.download import PhotoUnavailable
from store_builder.jobs.services import Services
from store_builder.jobs.worker import Worker
from store_builder.marketplace.fake import FakeSearch
from store_builder.models_gateway.images import StandInImageModel
from tests.fakes.coding_model import BRAND, FakeModel, plan
from tests.fakes.sandbox import FakeSandboxes

# Another name lets groups of tests run side by side.
NAME = os.environ.get("TEST_DATABASE", "store_builder_test")
API = "/api/v1"
BRIEF = {
    "description": "Hand-poured candles made from local beeswax.",
    "category": "Candles",
    "target_customers": "People who like natural homes",
    "business_name": "Bee & Co",
    "currency": "KES",
}


CONTACT = {"name": "Bee Keeper", "email": "bee@example.com", "phone": "", "whatsapp": False}


class Shop:
    """One signed-in owner with a submitted brief, and a worker that runs when told to."""

    def __init__(self, app: FastAPI, client: TestClient, checkpoints: Any, email: str) -> None:
        self.app, self.client, self.checkpoints = app, client, checkpoints
        account = {"email": email, "password": "a long test password"}
        assert client.post(f"{API}/auth/register", json=account).status_code == 201
        self.call(self.confirm, email)
        workspace = client.post(f"{API}/workspaces", json={"name": "Shop"}).json()
        self.path = f"{API}/workspaces/{workspace['id']}"
        assert client.put(f"{self.path}/brief", json=BRIEF).status_code == 200
        assert client.put(f"{self.path}/contact", json=CONTACT).status_code == 200
        self.usage_limit = 60_000
        self.search: Any = FakeSearch()
        self.images: Any = StandInImageModel()
        self.sandboxes: Any = FakeSandboxes()
        # Its stores read the products from this very API.
        self.publisher: Any = FakePublisher(httpx.ASGITransport(app=app))
        self.supplier_photo: Any = PhotoUnavailable("none in tests")

    async def confirm(self, email: str) -> None:
        """As if the owner had opened the link in the message."""
        change = {"$set": {"confirmed_at": datetime.now(UTC)}}
        await self.db["users"].update_one({"email": email}, change)

    @property
    def db(self) -> Any:
        return self.app.state.mongo[NAME]

    def submit(self) -> None:
        assert self.client.post(f"{self.path}/brief/submit").status_code == 200

    def start(self) -> dict:
        response = self.client.post(f"{self.path}/jobs", json={"kind": "create_store"})
        assert response.status_code == 202, response.text
        return response.json()

    def services(self, model: Any) -> Services:
        return Services(
            model,
            self.checkpoints,
            self.search,
            self.usage_limit,
            images=self.images,
            fetch_photo=self.fetch_photo,
            sandboxes=self.sandboxes,
            publisher=self.publisher,
            publish_pause=0,
            retry_delay=lambda _: 0,
            answers=AnswerData(self.db),
        )

    async def fetch_photo(self, address: str) -> bytes:
        if isinstance(self.supplier_photo, Exception):
            raise self.supplier_photo
        return bytes(self.supplier_photo)

    def work(self, model: Any) -> dict:
        """Lets a new worker, which remembers nothing, take one job as far as it can."""
        self.call(Worker(JobQueueData(self.db), services=self.services(model)).run_next)
        return self.job()

    def call(self, function: Callable[..., Any], *args: Any) -> Any:
        assert self.client.portal
        return self.client.portal.call(function, *args)

    def job(self) -> dict:
        return self.client.get(f"{self.path}/jobs").json()[0]

    def post(self, path: str, body: Any = None) -> Any:
        return self.client.post(f"{self.path}/{path}", json=body)

    def summary(self) -> dict | None:
        return self.client.get(f"{self.path}/brief/summary").json()

    def records(self, collection: str, query: dict | None = None) -> list[dict]:
        async def read() -> list[dict]:
            return await self.db[collection].find(query or {}).to_list()

        return self.call(read)

    def attempts(self) -> list[str]:
        return [e["details"]["result"] for e in self.records("events", {"type": "agent.attempt"})]

    def confirm_plan(self) -> None:
        """Leaves a confirmed plan, and a job that is about to make the brand."""
        self.start()
        assert self.work(FakeModel(plan()))["waiting_for"] == "confirm_business"
        summary = self.summary()
        assert summary
        body = {"revision": summary["revision"]}
        assert self.post("brief/summary/confirm", body).status_code == 200

    def make_brand(self, **changes: Any) -> dict:
        self.confirm_plan()
        assert self.work(FakeModel({**BRAND, **changes}))["status"] == "succeeded"
        return self.brand()

    def brand(self) -> Any:
        return self.client.get(f"{self.path}/brand").json()

    def catalog(self) -> Any:
        return self.client.get(f"{self.path}/products").json()

    def make_products(self, model: Any = None, **changes: Any) -> dict:
        """A store in dollars whose plan is confirmed, with suggested products."""
        self.client.put(f"{self.path}/brief", json={**BRIEF, "currency": "USD"})
        self.submit()
        self.start()
        self.work(FakeModel(plan(**changes)))
        summary = self.summary()
        assert summary
        self.post("brief/summary/confirm", {"revision": summary["revision"]})
        done = self.work(model or FakeModel(BRAND))
        assert done["status"] == "succeeded", done
        return self.catalog()
