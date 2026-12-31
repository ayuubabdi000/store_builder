"""Sends letters through Lettr (specs/013-email/contracts/lettr.md). Nothing else knows Lettr."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from email.utils import parseaddr
from typing import Any, Literal

import httpx

from store_builder.mail.base import Left, Letter, MailPaused, MailRefused, MailUnavailable

ADDRESS = "https://app.lettr.com/api/emails"
SECONDS = 20.0
MOST_ANSWER = 64 * 1024
LOOK_AGAIN = timedelta(minutes=10)  # after a wrong setting. 5 wrong keys block us for 15 minutes.
SPANS: dict[Literal["hour", "day", "month"], str] = {
    "hour": "Hourly",
    "day": "Daily",
    "month": "Monthly",
}


class LettrMail:
    name = "lettr"
    safe_to_repeat = True  # within 24 hours
    gap = 0.5  # it takes 3 a second

    def __init__(
        self, key: str, sender: str, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._key, self._transport = key, transport
        self._name, self._from = parseaddr(sender)

    async def send(self, letter: Letter) -> list[Left]:
        status, headers, answer = await self._ask(letter)
        if status == 200:
            accepted = answer.get("data")
            if isinstance(accepted, dict) and accepted.get("accepted") == 0:
                raise MailRefused("nobody accepted", address=True)
            return _left(headers)
        code = answer.get("error_code")
        code = code if isinstance(code, str) else ""
        if status == 409 and code == "idempotency_key_conflict":
            return _left(headers)  # an earlier try arrived, with an older link in it
        raise _problem(status, code, headers, answer)

    def _body(self, letter: Letter) -> dict[str, Any]:
        body: dict[str, Any] = {
            "from": self._from,
            "from_name": letter.sender or self._name or "Store Builder",
            "to": [letter.to],
            "subject": letter.subject,
            "text": letter.text,
            "tag": letter.kind[:64] or "other",
            "headers": {"Auto-Submitted": "auto-generated"},
            # Never followed, never changed on the way, and what people write stays as it is.
            "options": {
                "open_tracking": False,
                "click_tracking": False,
                "perform_substitutions": False,
                "transactional": not letter.news,  # then it has a way to leave the list
            },
        }
        if letter.news:
            body["headers"]["List-Id"] = f"<{letter.news}>"
        if letter.html:
            body["html"] = letter.html
        if letter.answers_to:
            body["reply_to"] = letter.answers_to
        if letter.number:
            body["metadata"] = {"message": str(letter.number)}
        return body

    async def _ask(self, letter: Letter) -> tuple[int, httpx.Headers, dict[str, Any]]:
        headers = {"Authorization": f"Bearer {self._key}"}
        if letter.number:
            headers["Idempotency-Key"] = str(letter.number)
        data = bytearray()
        try:
            async with (
                asyncio.timeout(SECONDS),
                httpx.AsyncClient(
                    transport=self._transport, follow_redirects=False, timeout=SECONDS
                ) as client,
                client.stream(
                    "POST", ADDRESS, json=self._body(letter), headers=headers
                ) as response,
            ):
                async for part in response.aiter_bytes():
                    data += part
                    if len(data) > MOST_ANSWER:
                        break
        except (httpx.ConnectError, httpx.ConnectTimeout) as problem:
            raise MailUnavailable(type(problem).__name__) from None
        except (httpx.HTTPError, TimeoutError) as problem:
            raise MailUnavailable(type(problem).__name__, maybe=True) from None
        try:
            answer = json.loads(data)
        except ValueError:
            answer = {}
        return response.status_code, response.headers, answer if isinstance(answer, dict) else {}


def _problem(
    status: int, code: str, headers: httpx.Headers, answer: dict[str, Any]
) -> MailUnavailable | MailRefused | MailPaused:
    """Only the kind of problem. The service's own words may repeat the address."""
    now = datetime.now(UTC)
    after = _number(headers.get("Retry-After"))
    if status == 429 and code.endswith("quota_exceeded"):
        span = {"hourly_quota_exceeded": "Hourly", "daily_quota_exceeded": "Daily"}.get(
            code, "Monthly"
        )
        # Of a month, it is asked again each hour, because the operator can change the plan.
        until = _moment(headers.get(f"X-{span}-Reset")) if span != "Monthly" else None
        if until is None or until <= now:
            until = now + timedelta(hours=1)
        return MailPaused(code, until)
    if status == 429:
        return MailUnavailable("too_many", after=after or 5)
    if status == 409:
        return MailUnavailable("still_working", maybe=True, after=after or 5)
    if status == 422:
        errors = answer.get("errors")
        names = errors if isinstance(errors, dict) else {}
        whom = any(str(name).split(".")[0] == "to" for name in names)
        return MailRefused("not_valid", address=whom)
    if status in (400, 401, 403):
        return MailPaused(f"setting_{status}", now + LOOK_AGAIN, wrong=True)
    if status == 503:
        return MailUnavailable("status_503", after=after)
    return MailUnavailable(f"status_{status}", maybe=status == 200 or status >= 500)


def _number(value: str | None) -> int | None:
    return int(value) if value and value.isascii() and value.isdigit() and len(value) < 12 else None


def _moment(value: str | None) -> datetime | None:
    number = _number(value)
    return datetime.fromtimestamp(number, UTC) if number else None


def _left(headers: httpx.Headers) -> list[Left]:
    """Only free and new accounts are told. Others have no such headers."""
    found = []
    for span, name in SPANS.items():
        limit = _number(headers.get(f"X-{name}-Limit"))
        left = _number(headers.get(f"X-{name}-Remaining"))
        until = _moment(headers.get(f"X-{name}-Reset"))
        if limit is not None and left is not None and until is not None:
            found.append(Left(span, limit, left, until))
    return found
