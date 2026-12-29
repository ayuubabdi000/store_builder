"""Buying more credits, by hand and with a coin. They arrive once (008, FR-709, FR-710)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.accounts.activation import confirm_by_hand, confirm_checkout
from store_builder.core.database import CreditData, PurchaseData
from store_builder.core.days import add_months
from store_builder.payments.watching import FROM
from tests.crediting import give_plan, left, switch_on
from tests.filled import Owner, new_owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.paying import COIN, Paying, paying
from tests.shop import API

MINE = f"{API}/account/credits"
PACK = {"credits": 500, "price_minor": 500, "currency": "USD"}
HAND = {**PACK, "reference": "TX-98765"}
BY_COIN = {"credits": 500, "price_minor": 500, **COIN}


@pytest.fixture(autouse=True)
def limits(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits = "on"
    yield
    app.state.settings.owner_limits = "off"


@pytest.fixture
def buyer(paying: Paying) -> Paying:
    """An owner with a running plan and 300 credits, and an operator who sells more."""
    paying.owner.call(switch_on, paying.owner.db)
    paying.owner.call(give_plan, paying.owner.db, paying.owner.id)
    assert paying.boss.client.put(f"{OP}/credits", json={"pack": PACK}).status_code == 200
    said = paying.boss.client.put(f"{OP}/how-to-pay", json={"text": "Mobile money 0000, to Boss"})
    assert said.status_code == 200
    return paying


def seen(paying: Paying) -> dict:
    answer = paying.owner.client.get(MINE)
    assert answer.status_code == 200, answer.text
    return answer.json()


def without_plan(paying: Paying) -> None:
    async def go() -> None:
        over = {"plan.paid_until": datetime.now(UTC) - timedelta(seconds=1)}
        await paying.owner.db["users"].update_one({"_id": paying.owner.id}, {"$set": over})

    paying.owner.call(go)


def open_page(paying: Paying) -> str:
    started = paying.owner.post(f"{MINE}/checkouts", BY_COIN)
    assert started.status_code == 201, started.text
    return list(paying.service.payments)[-1]


def waiting(paying: Paying) -> dict:
    [one] = paying.boss.client.get(f"{OP}/plan-payments").json()
    return one


def bought(paying: Paying) -> list[tuple[int, int]]:
    query = {"what": "bought"}
    return [(one["amount"], one["after"]) for one in paying.records("credit_changes", query)]


def test_what_is_offered(buyer: Paying) -> None:
    found = seen(buyer)
    assert found["offer"] == PACK and found["how_to_pay"] == "Mobile money 0000, to Boss"
    assert found["coins"][0] == COIN and found["payments"] == [] and found["checkout"] is None
    assert found["reason"].startswith("SB-")


def test_by_hand(buyer: Paying) -> None:
    assert buyer.owner.post(f"{MINE}/payments", HAND).status_code == 201
    assert code(buyer.owner.post(f"{MINE}/payments", HAND)) == "payment_waiting"
    assert seen(buyer)["left"] == 300 and seen(buyer)["payments"][0]["state"] == "waiting"
    asked = waiting(buyer)
    assert (asked["buys"], asked["name"], asked["price_minor"]) == ("credits", "500 credits", 500)
    assert asked["email"] == buyer.owner.email and asked["should_say"] == seen(buyer)["reason"]
    assert buyer.boss.client.get(f"{OP}/overview").json()["plan_payments"] == 1
    path = f"{OP}/plan-payments/{asked['id']}"
    assert buyer.boss.post(path, {"decision": "confirmed"}).status_code == 204
    assert code(buyer.boss.post(path, {"decision": "confirmed"})) == "decided_already"
    found = seen(buyer)
    assert found["left"] == 800 and bought(buyer) == [(500, 800)]
    [purse] = found["others"]
    end = datetime.fromisoformat(purse["until"])
    assert abs(end - add_months(datetime.now(UTC), 12)) < timedelta(minutes=5)
    # The plan did not change.
    assert buyer.records("plan_payments") == []
    assert buyer.boss.client.get(f"{OP}/earnings").json()["money"] == [
        {"currency": "USD", "minor": 500}
    ]


def test_refused_by_hand(buyer: Paying) -> None:
    assert buyer.owner.post(f"{MINE}/payments", HAND).status_code == 201
    path = f"{OP}/plan-payments/{waiting(buyer)['id']}"
    said = {"decision": "refused", "why": "Nothing has arrived."}
    assert buyer.boss.post(path, said).status_code == 204
    found = seen(buyer)
    assert found["left"] == 300 and found["payments"][0]["why"] == "Nothing has arrived."
    assert buyer.owner.post(f"{MINE}/payments", HAND).status_code == 201


def test_with_a_coin(buyer: Paying) -> None:
    payment_id = open_page(buyer)
    [sent] = buyer.service.sent
    assert buyer.owner.email not in str(sent) and "/account/credits" in str(sent)
    shown = seen(buyer)["checkout"]
    assert (shown["state"], float(shown["due"]), shown["credits"]) == ("open", 5, 500)
    buyer.service.becomes(payment_id, "confirming")
    buyer.tell(payment_id)
    buyer.work()
    assert seen(buyer)["checkout"]["state"] == "seen" and seen(buyer)["left"] == 300
    buyer.service.becomes(payment_id, "confirmed")
    buyer.tell(payment_id)
    assert seen(buyer)["left"] == 300  # the message alone gives nothing
    buyer.work()
    assert seen(buyer)["left"] == 800 and seen(buyer)["checkout"] is None
    # The same news again and again.
    for _ in range(3):
        buyer.tell(payment_id)
        buyer.owner.post(f"{MINE}/checkouts/look")
        buyer.work(timedelta(hours=2))
    assert seen(buyer)["left"] == 800 and bought(buyer) == [(500, 800)]
    [payment] = buyer.records("credit_payments")
    assert payment["by"] == "chainpayments" and payment["state"] == "confirmed"
    assert buyer.records("plan_payments") == [] and buyer.records("checkouts") == []


def test_twenty_at_once_give_them_once(buyer: Paying) -> None:
    payment_id = open_page(buyer)
    buyer.service.becomes(payment_id, "confirmed")
    [checkout] = buyer.records("credit_checkouts")
    assert buyer.owner.post(f"{MINE}/payments", HAND).status_code == 201
    by_hand = UUID(waiting(buyer)["id"])
    data, settings = PurchaseData(buyer.owner.db), buyer.app.state.settings
    now, found = datetime.now(UTC), {"received": "5.00", "tx": "0x1"}

    async def together() -> list[Any]:
        first = (
            confirm_checkout(data, settings, checkout["_id"], FROM, found, now) for _ in range(10)
        )
        second = (confirm_by_hand(data, settings, by_hand, now) for _ in range(10))
        return await asyncio.gather(*first, *second)

    done = [one for one in buyer.owner.call(together) if one is not None]
    assert len(done) == 2  # one of each kind, because these are two purchases
    assert seen(buyer)["left"] == 1_300 and len(bought(buyer)) == 2
    assert buyer.owner.call(CreditData(buyer.owner.db).wrong_sums) == []


def test_without_a_running_plan(buyer: Paying) -> None:
    without_plan(buyer)
    assert seen(buyer)["offer"] is None
    assert code(buyer.owner.post(f"{MINE}/payments", HAND)) == "no_plan"
    assert code(buyer.owner.post(f"{MINE}/checkouts", BY_COIN)) == "no_plan"
    assert buyer.service.sent == []


def test_a_plan_that_ends_while_somebody_pays(buyer: Paying) -> None:
    """The money is there, so the credits come. They wait for the next plan."""
    payment_id = open_page(buyer)
    without_plan(buyer)
    buyer.service.becomes(payment_id, "confirmed")
    buyer.tell(payment_id)
    buyer.work()
    found = seen(buyer)
    assert found["left"] == 800 and found["runs"] is False


@pytest.mark.parametrize("change", ["other_price", "other_number", "gone", "euro"])
def test_only_what_was_seen(buyer: Paying, change: str) -> None:
    new = {
        "other_price": {**PACK, "price_minor": 700},
        "other_number": {**PACK, "credits": 400},
        "gone": None,
        "euro": {**PACK, "currency": "EUR"},
    }[change]
    assert buyer.boss.client.put(f"{OP}/credits", json={"pack": new}).status_code == 200
    expected = "pack_ended" if change == "gone" else "price_changed"
    assert code(buyer.owner.post(f"{MINE}/payments", HAND)) == expected
    refused = buyer.owner.post(f"{MINE}/checkouts", BY_COIN)
    assert refused.status_code in (409, 422) and buyer.service.sent == []


def test_what_was_agreed_counts(buyer: Paying) -> None:
    payment_id = open_page(buyer)
    dearer = {"pack": {**PACK, "credits": 100}}
    assert buyer.boss.client.put(f"{OP}/credits", json=dearer).status_code == 200
    buyer.service.becomes(payment_id, "confirmed")
    buyer.tell(payment_id)
    buyer.work()
    assert seen(buyer)["left"] == 800


def test_an_unclear_payment_needs_the_operator(buyer: Paying) -> None:
    payment_id = open_page(buyer)
    buyer.service.becomes(payment_id, "expired_received", 5.0)
    buyer.tell(payment_id)
    buyer.work()
    assert seen(buyer)["left"] == 300 and seen(buyer)["checkout"]["state"] == "unclear"
    assert buyer.boss.client.get(f"{OP}/overview").json()["checkouts"] == 1
    [shown] = buyer.boss.client.get(f"{OP}/checkouts").json()
    assert (shown["buys"], shown["name"], shown["why"]) == ("credits", "500 credits", "late")
    path, yes = f"{OP}/checkouts/{shown['id']}", {"decision": "paid", "why": "It is in my wallet."}
    assert buyer.boss.post(path, yes).status_code == 204
    assert code(buyer.boss.post(path, yes)) == "decided_already"
    assert seen(buyer)["left"] == 800 and bought(buyer) == [(500, 800)]


def test_both_kinds_beside_each_other(buyer: Paying) -> None:
    """A plan and credits at the same moment. Each payment does only its own."""
    plan = buyer.plan()
    first = buyer.open(plan)
    second = open_page(buyer)
    assert first != second
    until = buyer.seen()["paid_until"]
    buyer.service.becomes(second, "confirmed")
    buyer.tell(second)
    buyer.work()
    assert seen(buyer)["left"] == 800 and buyer.seen()["paid_until"] == until
    buyer.service.becomes(first, "confirmed")
    buyer.tell(first)
    buyer.work()
    assert seen(buyer)["left"] == 800 and buyer.seen()["paid_until"] > until
    # The yes for one is never the yes for the other.
    assert len(buyer.records("plan_payments")) == len(buyer.records("credit_payments")) == 1


def test_monthly_ones_are_used_first(buyer: Paying) -> None:
    assert buyer.owner.post(f"{MINE}/payments", HAND).status_code == 201
    path = f"{OP}/plan-payments/{waiting(buyer)['id']}"
    assert buyer.boss.post(path, {"decision": "confirmed"}).status_code == 204

    async def spend() -> None:
        data, now = CreditData(buyer.owner.db), datetime.now(UTC)
        await data.change(
            buyer.owner.id, now, "x", lambda book: book.hold(310, "x", job_id=uuid4())
        )

    buyer.owner.call(spend)
    found = seen(buyer)
    assert found["month"]["left"] == 0 and found["others"][0]["left"] == 490


def test_before_the_day_nothing_is_sold(paying: Paying) -> None:
    paying.owner.call(give_plan, paying.owner.db, paying.owner.id)
    assert paying.boss.client.put(f"{OP}/credits", json={"pack": PACK}).status_code == 200
    assert seen(paying)["offer"] is None
    assert code(paying.owner.post(f"{MINE}/checkouts", BY_COIN)) == "pack_ended"


def test_who_cannot_buy(buyer: Paying) -> None:
    assert code(buyer.boss.post(f"{MINE}/payments", HAND)) == "yourself"
    anybody = TestClient(buyer.app, headers=dict(buyer.owner.client.headers))
    anybody.portal = buyer.owner.client.portal
    assert anybody.post(f"{MINE}/payments", json=HAND).status_code == 401
    other = new_owner(buyer.app, buyer.client, "other@example.com")
    open_page(buyer)
    found = other.client.get(MINE).json()
    assert found["payments"] == [] and found["checkout"] is None and found["offer"] is None
    other.post(f"{MINE}/checkouts/look")
    assert buyer.work() == 0
    assert other.client.put(f"{OP}/credits", json={"pack": PACK}).status_code == 404


@pytest.mark.parametrize(
    "wrong", [{"credits": 0}, {"credits": 100_001}, {"price_minor": 0}, {"currency": "usd"},
              {"more": 1}],
)  # fmt: skip
def test_wrong_packs(buyer: Paying, wrong: dict) -> None:
    said = buyer.boss.client.put(f"{OP}/credits", json={"pack": {**PACK, **wrong}})
    assert said.status_code == 422


def test_wrong_numbers_of_a_payment(buyer: Paying) -> None:
    refused = buyer.owner.post(
        f"{MINE}/payments", {**HAND, "reference": "4242 4242 4242 4242 xx !"}
    )
    assert refused.status_code == 422
