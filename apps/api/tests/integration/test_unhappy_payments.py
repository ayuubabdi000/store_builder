"""Too little, too late, no answer, and what the operator decides (007, User Stories 3 and 4)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from store_builder.core.database import PlanData, SignData
from store_builder.health.status import look as look_at_parts
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_plans import ends, go_round
from tests.paying import Paying, paying


def news(paying: Paying, payment_id: str, status: str, received: float | None = None) -> str:
    """Something changes, a message comes, and the worker looks. Returns the state."""
    paying.service.becomes(payment_id, status, received)
    paying.tell(payment_id)
    paying.work()
    return paying.checkout()["state"]


def test_nobody_paid(paying: Paying) -> None:
    plan = paying.plan()
    payment_id = paying.open(plan)
    assert news(paying, payment_id, "expired") == "ended"
    shown = paying.seen()["checkout"]
    assert (shown["state"], shown["url"]) == ("ended", None)
    assert paying.work(timedelta(days=2)) == 0  # it is not asked for ever
    assert paying.start(plan).status_code == 201


def test_the_rest_arrives(paying: Paying) -> None:
    plan = paying.plan()
    payment_id = paying.open(plan)
    assert news(paying, payment_id, "underpaid", 5) == "short"
    shown = paying.seen()["checkout"]
    assert (shown["received"], shown["due"]) == ("5", "9.99")
    assert code(paying.start(plan)) == "payment_seen"
    assert paying.seen()["state"] == "none"
    assert news(paying, payment_id, "confirmed", 9.99) == "paid"
    assert paying.seen()["state"] == "runs"


def test_the_rest_never_arrives(paying: Paying) -> None:
    payment_id = paying.open()
    news(paying, payment_id, "underpaid", 5)
    assert paying.work(timedelta(hours=3)) == 1
    assert paying.checkout()["state"] == "short"

    async def old() -> None:
        change = {
            "expires_at": datetime.now(UTC) - timedelta(hours=26),
            "look_at": datetime.now(UTC),
        }
        await paying.owner.db["checkouts"].update_one({}, {"$set": change})

    paying.owner.call(old)
    paying.work()
    assert (paying.checkout()["state"], paying.checkout()["why"]) == ("unclear", "rest_missing")


def test_too_late_and_then_accepted_by_them(paying: Paying) -> None:
    payment_id = paying.open()
    assert news(paying, payment_id, "expired") == "ended"
    assert news(paying, payment_id, "expired_received", 9.99) == "unclear"
    assert paying.seen()["checkout"]["why"] is None  # the owner does not read our words for it
    assert news(paying, payment_id, "confirmed") == "paid"
    assert paying.seen()["state"] == "runs"


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"receivedAmount": 9.98}, "less"),
        ({"expectedAmount": 1}, "other_amount"),
        ({"chain": "eth"}, "other_coin"),
        ({"externalId": "another"}, "other_payment"),
        ({"isTest": False}, "other_kind"),
        ({"status": "settled"}, "unknown_state"),
    ],
)
def test_paid_but_not_as_agreed(paying: Paying, change: dict[str, Any], why: str) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    paying.service.payments[payment_id] |= change
    paying.tell(payment_id)
    paying.work()
    assert (paying.checkout()["state"], paying.checkout()["why"]) == ("unclear", why)
    assert paying.seen()["state"] == "none" and paying.records("plan_payments") == []


def test_a_message_that_never_came(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    assert paying.work() == 0
    assert paying.work(timedelta(minutes=2)) == 1
    assert paying.seen()["state"] == "runs"


@pytest.mark.parametrize(
    ("answer", "trouble"),
    [
        (httpx.ReadTimeout("slow"), False),
        (httpx.Response(500), False),
        (httpx.Response(401), True),
        (httpx.Response(403), True),
        (httpx.Response(400, json={"error": "no active wallet"}), True),
    ],
)
def test_no_page_can_be_made(paying: Paying, answer: Any, trouble: bool) -> None:
    plan = paying.plan()
    paying.service.answers = [answer]
    refused = paying.start(plan)
    assert refused.status_code == 503 and code(refused) == "payments_away"
    assert "other way" in refused.json()["error"]["next_action"]
    assert paying.seen()["checkout"] is None

    async def parts() -> list[str]:
        state = paying.app.state
        return await look_at_parts(state.settings, state.mongo, datetime.now(UTC))

    assert ("payments" in paying.owner.call(parts)) is trouble
    # Nothing is in the way of trying again, and then the trouble is over.
    assert paying.start(plan).status_code == 201
    paying.work(timedelta(minutes=2))
    assert "payments" not in paying.owner.call(parts)


def test_it_does_not_answer_when_asked(paying: Paying) -> None:
    payment_id = paying.open()
    paying.service.becomes(payment_id, "confirmed")
    paying.service.answers = [httpx.ConnectError("no way"), httpx.Response(200, text="<html>")]
    paying.tell(payment_id)
    assert paying.work() == 1
    assert paying.checkout()["state"] == "open"
    assert paying.work(timedelta(minutes=2)) == 1
    assert paying.work(timedelta(minutes=4)) == 1
    assert paying.seen()["state"] == "runs"


def test_going_offline(paying: Paying, app: FastAPI) -> None:
    """A page that is only open protects nobody. Money that was seen does."""
    payment_id = paying.open()
    shop = paying.owner.add_store("Bee")

    async def had_a_plan() -> None:
        old = datetime.now(UTC) - timedelta(days=60)
        plan = {
            "name": "Old", "limits": dict.fromkeys(("stores", "online", "ai", "searches",
            "pictures"), 1), "since": old, "paid_until": old, "warned": [0], "stopped": False,
        }  # fmt: skip
        await paying.owner.db["users"].update_one(
            {"_id": paying.owner.id}, {"$set": {"plan": plan}}
        )

    paying.owner.call(had_a_plan)
    ends(paying.owner, -15)
    news(paying, payment_id, "confirming")
    assert go_round(app, paying.owner)["stopped"] == 0
    news(paying, payment_id, "expired")
    assert go_round(app, paying.owner)["stopped"] == 1
    assert paying.owner.record(shop)["closed_for"] == ["unpaid"]


def decide(paying: Paying, decision: str, why: str = "I looked into my wallet.") -> Any:
    path = f"{OP}/checkouts/{paying.checkout()['_id']}"
    return paying.boss.post(path, {"decision": decision, "why": why})


def test_the_operator_says_yes(paying: Paying) -> None:
    payment_id = paying.open()
    assert decide(paying, "paid").status_code == 409  # not before anything arrived
    news(paying, payment_id, "expired_received", 9.99)
    [shown] = paying.boss.client.get(f"{OP}/checkouts").json()
    assert (shown["state"], shown["why"], shown["received"]) == ("unclear", "late", "9.99")
    assert shown["email"] == paying.owner.email
    assert paying.boss.client.get(f"{OP}/overview").json()["checkouts"] == 1
    assert decide(paying, "paid", "").status_code == 422
    assert decide(paying, "paid").status_code == 204
    assert code(decide(paying, "paid")) == "decided_already"
    assert code(decide(paying, "refused")) == "decided_already"
    assert paying.seen()["state"] == "runs"
    # Their own late yes changes nothing any more.
    news(paying, payment_id, "confirmed")
    assert len(paying.records("plan_payments")) == 1


def test_the_operator_says_no(paying: Paying) -> None:
    payment_id = paying.open()
    news(paying, payment_id, "underpaid", 1)
    assert decide(paying, "refused", "I sent it back.").status_code == 204
    shown = paying.seen()["checkout"]
    assert (shown["state"], shown["why"]) == ("refused", "I sent it back.")
    assert news(paying, payment_id, "confirmed") == "refused"
    assert paying.seen()["state"] == "none"
    actions = {one["action"] for one in paying.records("operator_log")}
    assert "plan_payment_refused" in actions


def test_only_the_operator_decides(paying: Paying) -> None:
    payment_id = paying.open()
    news(paying, payment_id, "expired_received", 9.99)
    path = f"{OP}/checkouts/{paying.checkout()['_id']}"
    body = {"decision": "paid", "why": "Please."}
    assert paying.owner.post(path, body).status_code == 404
    assert paying.owner.client.get(f"{OP}/checkouts").status_code == 404
    assert paying.seen()["state"] == "none"
