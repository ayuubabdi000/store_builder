"""Paying for a plan through ChainPayments: the good way (007, User Story 1)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import io
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.accounts.activation import confirm_checkout
from store_builder.accounts.plans import bring_back
from store_builder.core.database import PlanData
from store_builder.payments.watching import FROM
from tests.filled import PASSWORD, Owner, new_owner
from tests.integration.test_operator import boss, code, inside, owner, secret
from tests.integration.test_plans import LIMITS, PLAN, ends, go_round, limits
from tests.paying import Paying, paying
from tests.shop import API


def test_from_choosing_to_a_running_plan(paying: Paying) -> None:
    plan = paying.plan()
    before = paying.seen()
    assert before["coins"][0] == {"chain": "tron", "token": "usdt"}
    assert [one["name"] for one in before["offers"]] == ["Small"]  # also without a way by hand
    payment_id = paying.open(plan)
    shown = paying.seen()["checkout"]
    assert (shown["state"], shown["due"]) == ("open", "9.99")
    assert shown["url"] == f"https://chainpayments.io/pay/{payment_id}"
    # They learn a number, and nothing about the owner.
    [sent] = paying.service.sent
    assert sent["externalId"] == str(paying.checkout()["_id"])
    assert sent["webhookUrl"] == "https://api.store.test/hooks/chainpayments"
    assert paying.owner.email not in str(paying.service.sent)

    # Coming back proves nothing.
    assert paying.owner.post(f"{PLAN}/checkouts/look").json()["state"] == "none"
    assert paying.work() == 1 and paying.seen()["state"] == "none"

    paying.service.becomes(payment_id, "confirming")
    paying.tell(payment_id)
    paying.work()
    assert paying.seen()["checkout"]["state"] == "seen"

    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    assert paying.seen()["state"] == "none"  # the message alone begins nothing
    paying.work()
    now = paying.seen()
    assert (now["state"], now["name"], now["checkout"]) == ("runs", "Small", None)
    assert now["payments"][0]["reference"] == f"0x{payment_id}"
    assert limits(paying.app, paying.owner) == LIMITS
    [paid] = paying.records("plan_payments")
    assert (paid["by"], paid["checkout_id"]) == ("chainpayments", paying.checkout()["_id"])


def test_stores_come_back_only_then(paying: Paying) -> None:
    payment_id = paying.open()
    shop, byhand = paying.owner.add_store("Bee"), paying.owner.add_store("Cat")
    assert paying.owner.post(f"{byhand.path}/offline").status_code == 200

    async def unpaid() -> None:
        closed = {"$push": {"closed_for": "unpaid"}}
        await paying.owner.db["stores"].update_many({}, closed)

    paying.owner.call(unpaid)
    paying.service.becomes(payment_id, "confirming")
    paying.tell(payment_id)
    paying.work()
    assert paying.owner.record(shop)["closed_for"] == ["unpaid"]
    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    paying.work()
    assert paying.owner.record(shop)["closed_for"] == []
    assert paying.owner.record(byhand)["closed_for"] == ["owner"]


def test_stopping_before_the_stores_are_back(
    paying: Paying, monkeypatch: pytest.MonkeyPatch
) -> None:
    payment_id = paying.open()
    shop = paying.owner.add_store("Bee")

    async def unpaid() -> None:
        change = {"$set": {"closed_for": ["unpaid"]}}
        await paying.owner.db["stores"].update_one({"_id": shop.id}, change)

    async def stopped(*_: Any) -> None:
        raise ConnectionError("the program stops here")

    paying.owner.call(unpaid)
    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    with monkeypatch.context() as broken:
        broken.setattr(PlanData, "put_back", stopped)
        paying.work()
    assert paying.seen()["state"] == "runs"
    assert paying.owner.record(shop)["closed_for"] == ["unpaid"]
    # The timer goes on, also without any payment service, and only once.
    settings, data = paying.app.state.settings, PlanData(paying.owner.db)
    assert paying.owner.call(bring_back, data, settings) == 1
    assert paying.owner.record(shop)["closed_for"] == []
    assert paying.owner.call(bring_back, data, settings) == 0


def test_twenty_at_once_begin_it_once(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    checkout, now = paying.checkout(), datetime.now(UTC)
    data, settings = PlanData(paying.owner.db), paying.app.state.settings

    async def together() -> list[Any]:
        found = {"received": "9.99", "tx": "0x1"}
        tries = (
            confirm_checkout(data, settings, checkout["_id"], FROM, found, now) for _ in range(20)
        )
        return await asyncio.gather(*tries)

    done = [one for one in paying.owner.call(together) if one is not None]
    assert len(done) == 1 and len(paying.records("plan_payments")) == 1
    until = datetime.fromisoformat(paying.seen()["paid_until"])
    assert until < now + timedelta(days=32)
    paying.tell(payment_id)
    paying.work()
    assert datetime.fromisoformat(paying.seen()["paid_until"]) == until


def test_each_month_is_a_payment_of_its_own(paying: Paying) -> None:
    plan = paying.plan()
    for months in (1, 2):
        payment_id = paying.open(plan)
        paying.service.becomes(payment_id, "overpaid", 12.0)
        paying.tell(payment_id)
        paying.work()
        until = datetime.fromisoformat(paying.seen()["paid_until"])
        assert abs((until - datetime.now(UTC)).days - 30 * months) <= 2
    assert len(paying.records("plan_payments")) == 2


def test_one_page_for_one_choice(paying: Paying) -> None:
    plan = paying.plan()
    paying.open(plan)
    again = paying.start(plan).json()["checkout"]
    assert again["url"].endswith("cmtest0001") and len(paying.service.sent) == 1
    # Another coin is another page. The old one is still watched.
    other = paying.start(plan, chain="polygon", token="usdc").json()["checkout"]
    assert other["url"].endswith("cmtest0002")
    states = {one["payment_id"]: one["state"] for one in paying.records("checkouts")}
    assert states == {"cmtest0001": "ended", "cmtest0002": "open"}
    assert paying.work(timedelta(minutes=2)) == 2
    states = {one["payment_id"]: one["state"] for one in paying.records("checkouts")}
    assert states == {"cmtest0001": "ended", "cmtest0002": "open"}
    paying.service.becomes("cmtest0001", "confirmed")
    paying.tell("cmtest0001")
    paying.work()
    assert paying.seen()["state"] == "runs"


def test_what_was_agreed_counts(paying: Paying) -> None:
    plan = paying.plan()
    payment_id = paying.open(plan)
    changed = {"name": "Small", "price_minor": 5000, "currency": "USD", "months": 1, **LIMITS}
    path = f"{API}/operator/plans/{plan['id']}"
    ended = paying.boss.client.put(path, json={**changed, "ai": 1, "state": "ended"})
    assert ended.status_code == 200
    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    paying.work()
    assert paying.seen()["payments"][0]["price_minor"] == 999
    assert limits(paying.app, paying.owner)["ai"] == 50


def test_what_cannot_be_chosen(paying: Paying) -> None:
    plan = paying.plan()
    assert code(paying.start({**plan, "price_minor": 1})) == "price_changed"
    assert paying.start(plan, chain="eth", token="usdt").status_code == 422
    euro = paying.plan(name="Euro", currency="EUR")
    assert paying.start(euro).status_code == 422
    assert [one["name"] for one in paying.seen()["offers"]] == ["Small"]
    assert code(paying.start(plan, who=paying.boss)) == "yourself"
    assert code(paying.start({**plan, "id": str(paying.owner.id)})) == "plan_ended"
    assert paying.service.sent == [] and paying.records("checkouts") == []


def test_others_see_nothing(paying: Paying) -> None:
    paying.open()
    other = new_owner(paying.app, paying.client, "other@example.com")
    assert other.client.get(PLAN).json()["checkout"] is None
    other.post(f"{PLAN}/checkouts/look")
    assert paying.work() == 0  # somebody else cannot make us ask about it
    anybody = TestClient(paying.app, headers=dict(paying.owner.client.headers))
    anybody.portal = paying.owner.client.portal
    assert anybody.post(f"{PLAN}/checkouts", json={}).status_code == 401


def test_off_means_as_before(app: FastAPI, inside: Owner, owner: Owner) -> None:
    from tests.integration.test_plans import buy, offer

    plan = offer(inside)
    found = owner.client.get(PLAN).json()
    assert found["coins"] == [] and found["checkout"] is None
    body = {"plan_id": plan["id"], "price_minor": 999, "chain": "tron", "token": "usdt"}
    assert owner.post(f"{PLAN}/checkouts", body).status_code == 404
    assert owner.post(f"{PLAN}/checkouts/look").status_code == 404
    assert owner.client.post("/hooks/chainpayments", content=b"{}").status_code == 404
    buy(inside, owner, plan)
    assert owner.client.get(PLAN).json()["state"] == "runs"


def test_it_belongs_to_the_owner(paying: Paying) -> None:
    payment_id = paying.open()
    got = paying.owner.post(f"{API}/account/download", {"password": PASSWORD})
    data = zipfile.ZipFile(io.BytesIO(got.content)).read("data.json").decode()
    assert payment_id in data

    async def leave() -> None:
        from store_builder.core.database import LeavingData

        await LeavingData(paying.owner.db)._delete_account(paying.owner.id)

    paying.owner.call(leave)
    assert paying.records("checkouts") == []
    # A payment for somebody who has left begins nothing, and breaks nothing.
    paying.service.becomes(payment_id, "confirmed")
    paying.tell(payment_id)
    assert paying.work() == 0
