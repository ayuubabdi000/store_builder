"""Takes in from Lettr what became of our emails (013, FR-1220, contracts/lettr.md).

A report can only count, mark an address as silent, or end a newsletter for its reader. It can
never send, delete, or show anything. Everybody on the internet can send something here, so the
password comes first.
"""

import base64
import binascii
import hmac
import json
import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response

from store_builder.core.config import Settings
from store_builder.core.database import MailData, NewsData, Record, SilentData

logger = logging.getLogger(__name__)
router = APIRouter(include_in_schema=False)
REPORTS = "/hooks/lettr"
NAME = "lettr"
MOST_BYTES = 1024 * 1024
MOST_EVENTS = 2_000
# What the bounce classes of Lettr mean for the address. A full mailbox or a short trouble is
# neither here nor counted, because Lettr tries again by itself.
NO_MAILBOX, BLOCKED = {"10", "30"}, {"25"}
SOFT = {"20", "21", "22", "23", "24", "40", "70", "100"}


def _knows(request: Request, password: str) -> bool:
    kind, _, given = request.headers.get("authorization", "").partition(" ")
    try:
        said = base64.b64decode(given, validate=True)
    except (binascii.Error, ValueError):
        said = b""
    right = f"{NAME}:{password}".encode()
    return hmac.compare_digest(said, right) and kind.lower() == "basic"


async def _body(request: Request) -> bytes | None:
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MOST_BYTES:
            return None
    return bytes(data)


def _events(listed: list[Any]) -> Iterator[Record]:
    """Each is {"msys": {"<category>": {...}}}. Anything else is left out."""
    for one in listed[:MOST_EVENTS]:
        inside = one.get("msys") if isinstance(one, dict) else None
        if isinstance(inside, dict):
            yield from (event for event in inside.values() if isinstance(event, dict))


def _number(event: Record) -> UUID | None:
    """Our own number, which we sent along."""
    meta = event.get("rcpt_meta")
    said = meta.get("message") if isinstance(meta, dict) else None
    try:
        return UUID(said) if isinstance(said, str) else None
    except ValueError:
        return None


@router.post(REPORTS)
async def take_in(request: Request) -> Response:
    settings: Settings = request.app.state.settings
    password = settings.mail_reports_password.get_secret_value()
    if settings.mail_provider != "lettr" or not password:
        return Response(status_code=404)
    if not _knows(request, password):
        logger.warning("a report about emails without the right password")
        return Response(status_code=401)
    body = await _body(request)
    if body is None:
        return Response(status_code=413)
    try:
        listed = json.loads(body)
    except ValueError:
        return Response(status_code=400)
    if not isinstance(listed, list):
        return Response(status_code=400)
    known = 0
    for event in _events(listed):
        known += await _one(request, event)
    logger.info("reports about emails", extra={"events": len(listed), "known": known})
    return Response(status_code=200)


async def _one(request: Request, event: Record) -> bool:
    kind, number, email = event.get("type"), _number(event), event.get("rcpt_to")
    if number is None or not isinstance(email, str):
        return False
    mail: MailData = request.app.state.mail
    silent: SilentData = request.app.state.silent
    news: NewsData = request.app.state.news
    now, bounce = datetime.now(UTC), str(event.get("bounce_class", ""))
    if kind == "delivery":
        return await mail.reported(number, "delivery", email, now) is not None
    if kind == "spam_complaint":
        found = await mail.reported(number, "spam", email, now)
        if found and "reader_id" in found:
            await news.end(found["reader_id"])
            if await news.too_many_complaints(found["on_store"], now):
                logger.warning("newsletters stopped", extra={"store_id": found["on_store"]})
        return found is not None
    if kind in ("list_unsubscribe", "link_unsubscribe"):
        return await news.left(number, email)
    if kind == "bounce" and bounce not in SOFT:
        if await mail.reported(number, "bounce", email, now) is None:
            return False
        if bounce in NO_MAILBOX:
            await silent.mark(email, "no_mailbox", now)
        elif bounce in BLOCKED:
            await silent.mark(email, "blocked", now)
        return True
    return False
