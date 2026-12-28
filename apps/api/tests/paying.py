"""An owner who pays through a pretended ChainPayments, for several groups of tests."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.core.database import AccessData, CheckoutData, PlanData, SignData
from store_builder.payments.chainpayments import ChainPayments
from store_builder.payments.watching import Watch
from tests.fakes.chainpayments import KEY, SECRET, FakeChainPayments, sign
from tests.filled import Owner
from tests.integration.test_plans import PAID, PLAN
from tests.shop import API

HOOK = "/hooks/chainpayments"
COIN = {"chain": "tron", "token": "usdt"}


class Paying:
    """The whole way: the owner, the service, its messages, and the worker."""

    def __init__(self, app: FastAPI, client: TestClient, boss: Owner, owner: Owner) -> None:
        self.app, self.client, self.boss, self.owner = app, client, boss, owner
        self.service = FakeChainPayments()
        settings = app.state.settings
        settings.payment_provider = "chainpayments"
        settings.chainpayments_api_key = SecretStr(KEY)
        settings.chainpayments_webhook_secret = SecretStr(SECRET)
        settings.public_api_url = "https://api.store.test"
        self.use_key(KEY)

    def use_key(self, key: str) -> None:
        self.app.state.payments = ChainPayments(key, self.service.transport)

    @property
    def data(self) -> CheckoutData:
        return CheckoutData(self.owner.db)

    def plan(self, **more: Any) -> dict:
        made = self.boss.post(f"{API}/operator/plans", {**PAID, **more})
        assert made.status_code == 201, made.text
        return next(one for one in made.json()["plans"] if one["name"] == more.get("name", "Small"))

    def start(self, plan: dict, who: Owner | None = None, **more: Any) -> Any:
        body = {"plan_id": plan["id"], "price_minor": plan["price_minor"], **COIN, **more}
        return (who or self.owner).post(f"{PLAN}/checkouts", body)

    def open(self, plan: dict | None = None) -> str:
        """Opens a page. Returns the number at the service."""
        started = self.start(plan or self.plan())
        assert started.status_code == 201, started.text
        return list(self.service.payments)[-1]

    def say(self, body: bytes, headers: dict[str, str] | None = None) -> int:
        given = sign(body) if headers is None else headers
        return self.client.post(HOOK, content=body, headers=given).status_code

    def tell(self, payment_id: str) -> None:
        assert self.say(self.service.message(payment_id)) == 200

    def watch(self) -> Watch:
        db, state = self.owner.db, self.app.state
        given = (CheckoutData(db), PlanData(db), AccessData(db), SignData(db))
        return Watch(state.payments, *given, state.settings)

    def work(self, later: timedelta = timedelta(0)) -> int:
        """The worker, until nothing is due any more. Returns how many it looked at."""

        async def go() -> int:
            count, watch = 0, self.watch()
            while await watch.look(datetime.now(UTC) + later):
                count += 1
            return count

        return self.owner.call(go)

    def seen(self) -> dict:
        return self.owner.client.get(PLAN).json()

    def records(self, name: str, query: dict | None = None) -> list[dict]:
        async def read() -> list[dict]:
            return await self.owner.db[name].find(query or {}).to_list()

        return self.owner.call(read)

    def checkout(self) -> dict:
        [one] = self.records("checkouts")
        return one


@pytest.fixture
def paying(app: FastAPI, client: TestClient, inside: Owner, owner: Owner) -> Iterator[Paying]:
    before = app.state.payments
    yield Paying(app, client, inside, owner)
    app.state.payments = before
