"""ChainPayments as its documentation describes it, without the internet."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

KEY = "test_not_a_real_key_0123456789"
SECRET = "not-a-real-signing-secret-0123456789"
PAID = ("confirmed", "overpaid")


class FakeChainPayments:
    """Keeps payments, answers both addresses, and signs messages."""

    def __init__(self) -> None:
        self.payments: dict[str, dict[str, Any]] = {}
        self.asked: list[httpx.Request] = []
        self.sent: list[dict[str, Any]] = []
        self.answers: list[httpx.Response | Exception] = []  # given first, instead of the real ones
        self.offset: float | None = None

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._answer)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        if self.answers:
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        if request.headers.get("authorization") != f"Bearer {KEY}":
            return httpx.Response(401, json={"error": "Unauthorized"})
        if request.method == "POST" and request.url.path == "/api/public/v1/payments":
            return self._create(json.loads(request.content))
        found = self.payments.get(request.url.path.rpartition("/")[2])
        if request.method != "GET" or found is None:
            return httpx.Response(404, json={"error": "Payment not found"})
        return httpx.Response(200, json=found)

    def _create(self, body: dict[str, Any]) -> httpx.Response:
        self.sent.append(body)
        payment_id = f"cmtest{len(self.payments) + 1:04}"
        amount = round(body["amount"] + (self.offset or 0), 2)
        end = (datetime.now(UTC) + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        same = {"id": payment_id, "chain": body["chain"], "token": body["token"]}
        self.payments[payment_id] = {
            **same,
            "status": "pending",
            "paid": False,
            "externalId": body["externalId"],
            "expectedAmount": amount,
            "amountOffset": self.offset,
            "receivedAmount": None,
            "txHash": None,
            "isTest": True,
            "expiresAt": end,
        }
        made = {**same, "amount": amount, "amountOffset": self.offset, "expiresAt": end}
        page = {"checkoutUrl": f"https://chainpayments.io/pay/{payment_id}", "walletAddress": "T1"}
        return httpx.Response(201, json={**made, **page})

    def becomes(
        self, payment_id: str, status: str, received: float | None = None, **more: Any
    ) -> None:
        one = self.payments[payment_id]
        if received is None and status in PAID:
            received = one["expectedAmount"]
        one |= {"status": status, "paid": status in PAID, "receivedAmount": received}
        one |= {"txHash": f"0x{payment_id}" if received else None, **more}

    def message(self, payment_id: str, **more: Any) -> bytes:
        one = self.payments[payment_id]
        payment = {
            name: value for name, value in one.items() if name not in ("isTest", "expiresAt")
        }
        status, received = one["status"], one["receivedAmount"]
        event = {
            "event": f"payment.{status}",
            "eventId": f"{payment_id}:{status}:{received}",
            "payment": payment,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        return json.dumps({**event, **more}).encode()


def sign(body: bytes, secret: str = SECRET) -> dict[str, str]:
    seal = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return {"X-Signature": seal, "Content-Type": "application/json"}
