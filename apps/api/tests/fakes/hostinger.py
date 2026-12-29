"""Answers of Hostinger as its official description 11.2.0 shows them, without the internet.

Every number, name, and price in here is invented.
"""

from typing import Any

import httpx

TOKEN = "not-a-real-hostinger-token-0123456789"
ITEM = "example-kvm2-usd-1m"
PERSON = {
    "first_name": "Zebediah", "last_name": "Invented", "company": None, "address_1": None,
    "address_2": None, "city": None, "state": None, "zip": None, "country": "NL", "phone": None,
    "email": "zebediah@example.com",
}  # fmt: skip
ORDER = {
    "id": 2957086, "subscription_id": "Azz353Uhl1xC54pR0", "status": "completed",
    "currency": "USD", "subtotal": 899, "total": 1088, "billing_address": PERSON,
    "created_at": "2026-12-29T11:54:22Z", "updated_at": "2026-12-29T11:54:22Z",
}  # fmt: skip
WAITS = {
    "id": 2957086, "subscription_id": "Azz353Uhl1xC54pR0", "status": "payment_initiated",
    "message": "Payment is being processed. The order will complete automatically once payment"
    " is confirmed.",
}  # fmt: skip
MACHINE = {
    "id": 17923, "firewall_group_id": None, "subscription_id": "Azz353Uhl1xC54pR0",
    "data_center_id": 19, "plan": "KVM 2", "hostname": "sb-0123456789ab", "state": "running",
    "actions_lock": "unlocked", "cpus": 2, "memory": 8192, "disk": 102400,
    "bandwidth": 8192000, "ns1": "1.1.1.1", "ns2": None,
    "ipv4": [{"id": 52347, "address": "203.0.113.20", "ptr": None}], "ipv6": None,
    "template": {"id": 1130, "name": "Ubuntu", "description": "Ubuntu", "documentation": None},
    "created_at": "2026-12-29T11:54:36.00000Z",
}  # fmt: skip
SUBSCRIPTION = {
    "id": "Azz353Uhl1xC54pR0", "name": "KVM 2", "status": "active", "billing_period": 1,
    "billing_period_unit": "month", "currency_code": "USD", "total_price": 899,
    "renewal_price": 1799, "is_auto_renewed": True, "created_at": "2026-12-29T11:54:22Z",
    "expires_at": "2027-01-29T11:54:22Z", "next_billing_at": None, "upgrade_prices": [],
}  # fmt: skip
PRICE = {
    "id": ITEM, "name": "KVM 2 (billed every month)", "currency": "USD", "price": 1799,
    "first_period_price": 899, "period": 1, "period_unit": "month",
}  # fmt: skip
CATALOG = {
    "id": "example-kvm2", "name": "KVM 2", "category": "VPS", "metadata": None, "prices": [PRICE],
}  # fmt: skip
CENTER = {
    "id": 19, "name": "xyz", "location": "nl", "city": "Inventedam", "continent": "Europe",
}  # fmt: skip
TEMPLATE = {"id": 1130, "name": "Ubuntu", "description": "Ubuntu", "documentation": None}
SCRIPT = {
    "id": 325, "name": "sb-0123456789ab", "content": "#!/bin/bash",
    "created_at": "2026-12-29T11:54:22Z", "updated_at": "2026-12-29T11:54:22Z",
}  # fmt: skip
RULE = {
    "id": 24541, "action": "accept", "protocol": "TCP", "port": "8443", "source": "custom",
    "source_detail": "203.0.113.7",
}  # fmt: skip
FIREWALL = {
    "id": 65224, "name": "store-builder", "is_synced": True, "rules": [RULE],
    "created_at": "2026-12-29T11:54:22Z", "updated_at": "2026-12-29T11:54:22Z",
}  # fmt: skip
ACTION = {
    "id": 8123712, "name": "firewall_activate", "state": "success",
    "created_at": "2026-12-29T11:54:22Z", "updated_at": "2026-12-29T11:54:22Z",
}  # fmt: skip


def paged(*entries: Any, page: int = 1, per_page: int = 50, total: int | None = None) -> Any:
    count = len(entries) if total is None else total
    return {
        "data": list(entries),
        "meta": {"current_page": page, "per_page": per_page, "total": count},
    }


class FakeHostinger:
    """Gives the answers one after the other, and remembers what was asked."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.asked: list[httpx.Request] = []

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._answer)

    @property
    def calls(self) -> list[tuple[str, str]]:
        return [(one.method, one.url.path) for one in self.asked]

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        assert self.answers, f"nobody expected {request.method} {request.url}"
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)
