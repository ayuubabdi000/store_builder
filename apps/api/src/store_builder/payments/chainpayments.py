"""ChainPayments (https://chainpayments.io/docs).

Written from its published documentation on 2026-12-28. Not checked against live answers yet (T747).
Only the two addresses in specs/007-chainpayments/contracts/chainpayments-api.md are used.
"""

import json
import re
from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx

from store_builder.payments.base import (
    Made,
    Order,
    PaymentMissing,
    PaymentsAway,
    PaymentsRefused,
    Seen,
)

# Fixed, so that no setting can send the key to somebody else.
ADDRESS = "https://chainpayments.io/api/public/v1"
PAGE = "https://chainpayments.io/"
TIMEOUT = 10.0
LONGEST_WAIT = 300.0
MOST_OFFSET = Decimal("1.00")  # more than that is another price than the owner has agreed to
LIVE, TEST = "crypt_", "test_"
ID = re.compile(r"[\w-]{1,100}", re.ASCII)


class ChainPayments:
    name = "chainpayments"

    def __init__(self, key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not key.startswith((LIVE, TEST)):
            raise ValueError("CHAINPAYMENTS_API_KEY must begin with crypt_ or test_")
        self.is_test = key.startswith(TEST)
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {key}"},
            transport=transport,
            timeout=TIMEOUT,
            follow_redirects=False,  # the key must not follow to another address
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _ask(self, method: str, path: str, body: str | None = None) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"} if body else {}
        try:
            answer = await self._client.request(
                method, ADDRESS + path, content=body, headers=headers
            )
        except httpx.HTTPError as problem:
            raise PaymentsAway(type(problem).__name__) from problem
        status = answer.status_code
        if status == 404 and method == "GET":
            raise PaymentMissing
        if status == 429 or status >= 500:
            raise PaymentsAway(f"status {status}", _wait(answer.headers.get("retry-after", "")))
        if status not in (200, 201):
            raise PaymentsRefused(f"status {status}{_field(answer)}")
        try:
            # Decimal, because 9.99 would not be exactly 9.99 as a floating number.
            found = json.loads(answer.text, parse_float=Decimal, parse_int=Decimal)
        except ValueError as problem:
            raise PaymentsAway("the service sent an unknown answer") from problem
        if not isinstance(found, dict):
            raise PaymentsAway("the service sent an unknown answer")
        return found

    async def create(self, order: Order) -> Made:
        chain, token = order.coin
        words = json.dumps(
            {
                "chain": chain,
                "token": token,
                "externalId": order.reference,
                "webhookUrl": order.message_url,
                "successUrl": order.back_url,
                "cancelUrl": order.back_url,
            }
        )
        # The amount is written as it is, and never goes through a floating number.
        found = await self._ask("POST", "/payments", f'{{"amount": {order.amount}, {words[1:]}')
        payment_id, url = found.get("id"), found.get("checkoutUrl")
        due, offset = _amount(found.get("amount")), found.get("amountOffset")
        added = Decimal(0) if offset is None else _amount(offset)
        if not (
            isinstance(payment_id, str)
            and ID.fullmatch(payment_id)
            and isinstance(url, str)
            and url.startswith(PAGE)
            and len(url) <= 500
            and (found.get("chain"), found.get("token")) == order.coin
            and due is not None
            and added is not None
            and added <= MOST_OFFSET
            and due == order.amount + added
        ):
            raise PaymentsRefused("the payment is not what was asked for")
        return Made(payment_id, url, due, added, _time(found.get("expiresAt")))

    async def read(self, payment_id: str) -> Seen:
        if not ID.fullmatch(payment_id):
            raise PaymentMissing
        found = await self._ask("GET", f"/payments/{payment_id}")
        status, paid, is_test = found.get("status"), found.get("paid"), found.get("isTest")
        if not (
            isinstance(found.get("id"), str)
            and isinstance(status, str)
            and isinstance(paid, bool)
            and isinstance(is_test, bool)
        ):
            raise PaymentsAway("the service sent an unknown answer")
        return Seen(
            id=found["id"],
            reference=_text(found.get("externalId")),
            is_test=is_test,
            status=status,
            paid=paid,
            chain=_text(found.get("chain")),
            token=_text(found.get("token")),
            expected=_amount(found.get("expectedAmount")),
            received=_amount(found.get("receivedAmount")),
            tx=_text(found.get("txHash")),
        )


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _amount(value: Any) -> Decimal | None:
    """Only real numbers. JSON also has NaN and Infinity, which would pass some comparisons."""
    if isinstance(value, Decimal) and value.is_finite() and 0 <= value < 10**12:
        return value
    return None


def _time(value: Any) -> datetime:
    try:
        found = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise PaymentsRefused("the payment has no end") from None
    if found.tzinfo is None:
        raise PaymentsRefused("the payment has no end")
    return found


def _wait(given: str) -> float:
    return min(float(given), LONGEST_WAIT) if re.fullmatch(r"\d{1,6}", given) else 0.0


def _field(answer: httpx.Response) -> str:
    """Which field was wrong, for the log. Never their text."""
    try:
        details = answer.json().get("details")
    except (ValueError, AttributeError):
        return ""
    names = [one for one in details if re.fullmatch(r"\w{1,30}", one)] if details else []
    return f", {' '.join(sorted(names)[:5])}" if names else ""
