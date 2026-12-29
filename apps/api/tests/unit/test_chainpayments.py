"""What we use of ChainPayments, and each way in which it can fail (007, FR-612, NFR-602)."""

import json
import logging
from decimal import Decimal
from typing import Any

import httpx
import pytest

from store_builder.payments.base import (
    Order,
    PaymentMissing,
    PaymentsAway,
    PaymentsRefused,
)
from store_builder.payments.chainpayments import ChainPayments
from tests.fakes.chainpayments import KEY, FakeChainPayments

ORDER = Order(
    "our-number", Decimal("9.99"), ("tron", "usdt"), "https://a.test/m", "https://a.test/b"
)
MADE = {
    "id": "cm1", "checkoutUrl": "https://chainpayments.io/pay/cm1", "amount": 9.99,
    "amountOffset": None, "chain": "tron", "token": "usdt", "expiresAt": "2027-01-01T00:00:00Z",
}  # fmt: skip


def service(*answers: httpx.Response | Exception) -> tuple[ChainPayments, FakeChainPayments]:
    fake = FakeChainPayments()
    fake.answers = list(answers)
    return ChainPayments(KEY, fake.transport), fake


async def test_the_whole_way() -> None:
    chain, fake = service()
    made = await chain.create(ORDER)
    assert (made.due, made.offset, chain.is_test) == (Decimal("9.99"), Decimal(0), True)
    [asked] = fake.asked
    assert str(asked.url) == "https://chainpayments.io/api/public/v1/payments"
    assert asked.headers["authorization"] == f"Bearer {KEY}"
    # Exactly this, and nothing about the owner.
    assert json.loads(asked.content) == {
        "amount": 9.99, "chain": "tron", "token": "usdt", "externalId": "our-number",
        "webhookUrl": "https://a.test/m", "successUrl": "https://a.test/b",
        "cancelUrl": "https://a.test/b",
    }  # fmt: skip
    fake.becomes(made.id, "confirmed")
    seen = await chain.read(made.id)
    assert (seen.paid, seen.received, seen.reference) == (True, Decimal("9.99"), "our-number")
    await chain.close()


async def test_a_small_amount_may_be_added() -> None:
    chain, _ = service(httpx.Response(201, json={**MADE, "amount": 10.08, "amountOffset": 0.09}))
    made = await chain.create(ORDER)
    assert (made.due, made.offset) == (Decimal("10.08"), Decimal("0.09"))


@pytest.mark.parametrize(
    "change",
    [
        {"id": None},
        {"id": "../x"},
        {"checkoutUrl": "https://chainpayments.io.evil.test/pay"},
        {"checkoutUrl": "http://chainpayments.io/pay"},
        {"checkoutUrl": None},
        {"chain": "eth"},
        {"token": "usdc"},
        {"amount": 99.9},
        {"amount": "9.99"},
        {"amount": 11.98, "amountOffset": 1.99},
        {"amount": 9.99, "amountOffset": "0"},
        {"expiresAt": "soon"},
        {"expiresAt": "2027-01-01T00:00:00"},
    ],
)
async def test_another_page_than_asked_for(change: dict[str, Any]) -> None:
    chain, _ = service(httpx.Response(201, json={**MADE, **change}))
    with pytest.raises(PaymentsRefused):
        await chain.create(ORDER)


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        (httpx.ConnectTimeout("slow"), PaymentsAway),
        (httpx.ReadTimeout("slow"), PaymentsAway),
        (httpx.ConnectError("no way"), PaymentsAway),
        (httpx.Response(429), PaymentsAway),
        (httpx.Response(500), PaymentsAway),
        (httpx.Response(503), PaymentsAway),
        (httpx.Response(200, text="<html>"), PaymentsAway),
        (httpx.Response(200, json=[]), PaymentsAway),
        (httpx.Response(400, json={"error": "x"}), PaymentsRefused),
        (httpx.Response(401, json={"error": "Unauthorized"}), PaymentsRefused),
        (httpx.Response(403), PaymentsRefused),
        (httpx.Response(409), PaymentsRefused),
        (httpx.Response(302, headers={"Location": "https://evil.test"}), PaymentsRefused),
    ],
)
async def test_failures(answer: Any, problem: type[Exception]) -> None:
    for ask in ("create", "read"):
        chain, fake = service(answer)
        with pytest.raises(problem):
            await (chain.create(ORDER) if ask == "create" else chain.read("cm1"))
        assert len(fake.asked) == 1  # whoever asks decides about asking again


async def test_waiting_as_long_as_they_say() -> None:
    for given, after in (("30", 30), ("9999", 300), ("soon", 0), ("-5", 0)):
        chain, _ = service(httpx.Response(503, headers={"Retry-After": given}))
        with pytest.raises(PaymentsAway) as away:
            await chain.read("cm1")
        assert away.value.after == after


async def test_reading() -> None:
    chain, fake = service()
    with pytest.raises(PaymentMissing):
        await chain.read("cm-unknown")
    with pytest.raises(PaymentMissing):
        await chain.read("../payment-links")
    assert len(fake.asked) == 1  # the second one never left
    good = {"id": "cm1", "status": "confirmed", "paid": True, "isTest": False}
    for change in ({"paid": "true"}, {"paid": 1}, {"isTest": None}, {"status": None}, {"id": 5}):
        chain, _ = service(httpx.Response(200, json={**good, **change}))
        with pytest.raises(PaymentsAway):
            await chain.read("cm1")
    text = '{"id":"cm1","status":"confirmed","paid":true,"isTest":false,"receivedAmount":NaN}'
    chain, _ = service(httpx.Response(200, text=text))
    assert (await chain.read("cm1")).received is None


async def test_the_key_is_in_no_error(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    details = {"error": KEY, "details": {"amount": {}, "bad name!": {}}}
    chain, _ = service(httpx.Response(400, json=details))
    with pytest.raises(PaymentsRefused) as refused:
        await chain.create(ORDER)
    assert str(refused.value) == "status 400, amount"
    assert KEY not in caplog.text
    with pytest.raises(ValueError) as wrong:
        ChainPayments("secret-of-somebody")
    assert "secret-of-somebody" not in str(wrong.value)
