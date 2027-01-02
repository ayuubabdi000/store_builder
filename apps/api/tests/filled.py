"""Owners whose stores have one record in every collection, for tests of closing and deleting."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import STORE_COLLECTIONS, Database
from tests.conftest import ORIGIN
from tests.security.test_store_isolation import EXAMPLES, NOW
from tests.shop import API

PASSWORD = "a long test password"
# Everything else in the database, and whether it belongs to somebody.
OF_PEOPLE = {
    "users",
    "sessions",
    "links",
    "messages",
    "reports",
    "reviews",
    "usage",
    "workspaces",
    "stores",
    "checkpoints",
    "checkpoint_writes",
}
OF_NOBODY = {
    "rules",
    "migrations",
    "rate_limits",
    "deletions",
    "server",
    "signs",
    "operator_log",
    "leaks",
    "plans",
    "plan_payments",
    "checkouts",
    "payment_events",
    "prices",
    "provider_costs",
    "job_costs",
    # Of an account. What becomes of them is in test_credits_leave.py.
    "credits",
    "credit_changes",
    "credit_months",
    "credit_payments",
    "credit_checkouts",
    # Of the operator. No store and no person is in them, except in `places` the ID of a store and
    # in `waiting_owners` the one of an account.
    "hosting_limits",
    "hosting_money",
    "hosting_offers",
    "server_money",
    "servers",
    "places",
    "server_looks",
    "server_orders",
    "waiting_owners",
    "traffic_settings",
    # Exchange rates, answers of searches without a name, and how many were paid for.
    "exchange_rates",
    "search_answers",
    "search_use",
    # How many emails went out, and fingerprints of addresses that do not work.
    "mail_days",
    "silent_addresses",
} | {
    "settings",
    "proofs",
    "grants",
}


@dataclass
class Store:
    id: UUID
    workspace: UUID
    name: str
    address: str

    @property
    def path(self) -> str:
        return f"{API}/workspaces/{self.workspace}"


@dataclass
class Owner:
    client: TestClient
    db: Database
    email: str
    id: UUID
    stores: list[Store] = field(default_factory=list)

    def call(self, function: Any, *args: Any) -> Any:
        assert self.client.portal
        return self.client.portal.call(function, *args)

    def post(self, path: str, body: Any = None) -> Any:
        return self.client.post(path, json=body)

    def record(self, store: Store) -> Any:
        async def read() -> Any:
            return await self.db["stores"].find_one({"_id": store.id})

        return self.call(read)

    def add_store(self, name: str, *, online: bool = True) -> Store:
        store = Store(uuid4(), uuid4(), name, f"{name.lower()}-{uuid4().hex[:8]}")
        self.stores.append(store)
        self.call(fill, self.db, self.id, store, online)
        return store


def new_owner(app: FastAPI, running: TestClient, email: str) -> Owner:
    client = TestClient(app, headers={"Origin": ORIGIN})
    client.portal = running.portal  # the program that runs already
    made = client.post(f"{API}/auth/register", json={"email": email, "password": PASSWORD})
    assert made.status_code == 201, made.text
    db = app.state.mongo[app.state.settings.mongodb_database]
    return Owner(client, db, email, UUID(made.json()["id"]))


async def fill(db: Database, owner_id: UUID, store: Store, online: bool) -> None:
    assert set(EXAMPLES) == STORE_COLLECTIONS, "a collection has no example"
    await db["workspaces"].insert_one(
        {
            "_id": store.workspace,
            "owner_id": owner_id,
            "name": store.name,
            "created_at": datetime.now(UTC),
        }
    )
    ids = {name: uuid4() for name in EXAMPLES}
    record: dict[str, Any] = {
        "_id": store.id,
        "workspace_id": store.workspace,
        "public_id": uuid4().hex,
        "status": "live" if online else "draft",
        "public_access": online,
        "created_at": NOW,
    }
    if online:
        record |= {
            "public_name": store.address,
            "shown_deployment_id": ids["deployments"],
            "live_deployment_id": ids["deployments"],
            "current_version_id": ids["store_versions"],
        }
    await db["stores"].insert_one(record)
    changes: dict[str, dict[str, Any]] = {
        "jobs": {"status": "succeeded"},
        "orders": {"cart_id": uuid4()},
        "deployments": {
            "job_id": ids["jobs"],
            "version_id": ids["store_versions"],
            "status": "live" if online else "failed",
            "provider": "server",
            "url": f"http://{store.address}.shops.localhost:8003",
        },
        "products": {"status": "approved"},
        "mail_choices": {"user_id": owner_id, "stop_key": uuid4().hex},
        "readers": {"stop_key": uuid4().hex},
        "brand_profiles": {"status": "approved", "name": store.name},
    }
    for name, example in EXAMPLES.items():
        one = {"_id": ids[name], "store_id": store.id, **example, **changes.get(name, {})}
        if one.get("job_id"):
            one["job_id"] = ids["jobs"]
        await db[name].insert_one(one)
    await db["reviews"].insert_one(
        {
            "_id": uuid4(),
            "on_store": store.id,
            "about": "product",
            "product_id": ids["products"],
            "rule_id": uuid4(),
            "found": store.name,
            "by": "word",
            "state": "waiting",
            "at": NOW,
        }
    )
    progress = {"thread_id": str(ids["jobs"]), "checkpoint_ns": "x", "checkpoint_id": uuid4().hex}
    await db["checkpoints"].insert_one({**progress})
    await db["checkpoint_writes"].insert_one({**progress, "task_id": "x", "idx": 0})


async def counts(db: Database) -> Counter[str]:
    """How many records each collection of people and stores has."""
    found: Counter[str] = Counter()
    for name in STORE_COLLECTIONS | OF_PEOPLE:
        found[name] = await db[name].count_documents({})
    return found


async def everything(db: Database) -> str:
    """All that is saved, as one text to search in."""
    texts = []
    for name in STORE_COLLECTIONS | OF_PEOPLE | {"deletions", "server"}:
        texts += [f"{name} {one!r}" for one in await db[name].find().to_list()]
    return "\n".join(texts)
