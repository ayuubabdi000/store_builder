"""Messages from ChainPayments (specs/007-chainpayments/contracts/webhook.md).

A message is only a knock on the door. It is believed enough to look at the payment sooner, and
never enough to begin a plan. Everybody on the internet can send something here.
"""

import hashlib
import hmac
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request, Response

from store_builder.core.config import Settings
from store_builder.core.database import CheckoutData
from store_builder.payments.service import MESSAGES

logger = logging.getLogger(__name__)
router = APIRouter(include_in_schema=False)
MOST_BYTES = 64 * 1024
HEX = re.compile(r"[0-9a-f]{64}")


def signed(secret: str, body: bytes, given: str) -> bool:
    """Over the bytes exactly as they came. Reading and writing JSON again would change them."""
    if not secret or not HEX.fullmatch(given.lower()):
        return False
    right = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(right, given.lower())


async def _body(request: Request) -> bytes | None:
    parts, size = [], 0
    async for part in request.stream():
        size += len(part)
        if size > MOST_BYTES:
            return None
        parts.append(part)
    return b"".join(parts)


@router.post(MESSAGES)
async def message(request: Request) -> Response:
    settings: Settings = request.app.state.settings
    if settings.payment_provider != "chainpayments":
        return Response(status_code=404)
    body = await _body(request)
    if body is None:
        return Response(status_code=413)
    secret = settings.chainpayments_webhook_secret.get_secret_value()
    if not signed(secret, body, request.headers.get("x-signature", "")):
        logger.warning("a payment message without a right signature")
        return Response(status_code=401)
    try:
        event = json.loads(body)
        name, event_id, payment = event["event"], event.get("eventId"), event.get("payment")
    except (ValueError, KeyError, TypeError, AttributeError):
        return Response(status_code=400)
    if not isinstance(name, str):
        return Response(status_code=400)
    if not name.startswith("payment."):
        return Response(status_code=200)  # such as "Send test"
    payment_id = payment.get("id") if isinstance(payment, dict) else None
    if not _short(event_id, 300) or not _short(payment_id, 100):
        return Response(status_code=400)
    checkouts: CheckoutData = request.app.state.checkouts
    for_credits: CheckoutData = request.app.state.credit_checkouts
    if await checkouts.event_seen(event_id):
        return Response(status_code=200)
    now = datetime.now(UTC)
    ours = [await one.knock({"payment_id": payment_id}, now) for one in (checkouts, for_credits)]
    if any(ours):
        # Kept only afterwards. If this stops in between, it comes again, and that does no harm.
        kept = {"_id": event_id, "payment_id": payment_id, "event": name[:60], "at": now}
        await checkouts.keep_event(kept)
        logger.info("payment message", extra={"payment": payment_id, "event": name[:60]})
    return Response(status_code=200)


def _short(value: Any, most: int) -> bool:
    return isinstance(value, str) and 0 < len(value) <= most
