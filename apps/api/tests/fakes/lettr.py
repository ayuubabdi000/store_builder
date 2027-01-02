"""An invented Lettr. Like the real one, it delivers a number once. It can fail in every way."""

import json
from collections import Counter
from collections.abc import Callable
from typing import Any

import httpx

KEY = "lttr_sandbox_" + "x" * 40
Answer = Callable[[httpx.Request], httpx.Response]


def says(status: int, code: str = "", errors: Any = None, **headers: str) -> Answer:
    body = {"message": "Not to amina@example.com.", "error_code": code, "errors": errors or {}}
    named = {name.replace("_", "-"): value for name, value in headers.items()}
    return lambda _: httpx.Response(status, json=body, headers=named)


class FakeLettr(httpx.MockTransport):
    def __init__(self) -> None:
        super().__init__(self._answer)
        self.asked: list[dict[str, Any]] = []
        self.keys: list[str] = []
        self.boxes: dict[str, dict[str, Any]] = {}  # number: what reached the person
        self.next: list[Answer | str] = []  # how the next requests go. "lost": only the answer is.
        self.headers: dict[str, str] = {}

    @property
    def got(self) -> Counter[str]:
        return Counter(one["to"][0] for one in self.boxes.values())

    def _answer(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert request.url == "https://app.lettr.com/api/emails"
        assert request.headers["authorization"] == f"Bearer {KEY}"
        self.asked.append(body)
        number = request.headers.get("idempotency-key", "")
        self.keys.append(number)
        plan = self.next.pop(0) if self.next else "good"
        if callable(plan):
            return plan(request)
        if plan == "away":
            raise httpx.ConnectError("no way there", request=request)
        before = self.boxes.get(number)
        if before is not None and before != body:
            return says(409, "idempotency_key_conflict")(request)
        self.boxes[number] = body
        if plan == "lost":
            raise httpx.ReadTimeout("no answer", request=request)
        data = {"request_id": "1", "accepted": 1, "rejected": 0}
        return httpx.Response(200, json={"message": "Queued.", "data": data}, headers=self.headers)
