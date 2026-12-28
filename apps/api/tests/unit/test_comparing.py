"""Paid only if every single part is what was agreed (007, FR-606)."""

from dataclasses import replace
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest

from store_builder.payments.base import Seen
from store_builder.payments.service import compare, price

NUMBER = uuid4()
OURS: dict[str, Any] = {
    "_id": NUMBER, "payment_id": "cm1", "chain": "tron", "token": "usdt", "is_test": False,
    "due": "10.08",
}  # fmt: skip
GOOD = Seen(
    id="cm1", reference=str(NUMBER), is_test=False, status="confirmed", paid=True, chain="tron",
    token="usdt", expected=Decimal("10.08"), received=Decimal("10.08"), tx="0x1",
)  # fmt: skip


def test_prices_are_exact() -> None:
    assert [str(price(one)) for one in (999, 1, 100, 1000000)] == [
        "9.99", "0.01", "1.00", "10000.00",
    ]  # fmt: skip


def test_as_agreed() -> None:
    assert compare(OURS, GOOD).state == "paid"
    more = replace(GOOD, status="overpaid", received=Decimal(11))
    assert compare(OURS, more).state == "paid"
    # The same number in another form.
    assert compare(OURS, replace(GOOD, expected=Decimal("10.080"))).state == "paid"


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"id": "cm2"}, "other_payment"),
        ({"reference": str(uuid4())}, "other_payment"),
        ({"reference": None}, "other_payment"),
        ({"is_test": True}, "other_kind"),
        ({"status": "pending"}, "unknown_state"),
        ({"status": "something_new"}, "unknown_state"),
        ({"chain": "eth"}, "other_coin"),
        ({"token": "usdc"}, "other_coin"),
        ({"chain": None}, "other_coin"),
        ({"expected": Decimal("10.07")}, "other_amount"),
        ({"expected": None}, "other_amount"),
        ({"received": Decimal("10.0799")}, "less"),
        ({"received": None}, "less"),
    ],
)
def test_one_difference_is_enough(change: dict[str, Any], why: str) -> None:
    verdict = compare(OURS, replace(GOOD, **change))
    assert (verdict.state, verdict.why) == ("unclear", why)


@pytest.mark.parametrize(
    ("status", "state"),
    [
        ("pending", "open"),
        ("confirming", "seen"),
        ("underpaid", "short"),
        ("expired", "ended"),
        ("expired_received", "unclear"),
        ("confirmed", None),  # but not marked as paid
        ("something_new", None),
    ],
)
def test_not_paid(status: str, state: str | None) -> None:
    seen = replace(GOOD, status=status, paid=False)
    assert compare(OURS, seen).state == state
    assert compare(OURS, replace(seen, reference="another")).state is None
