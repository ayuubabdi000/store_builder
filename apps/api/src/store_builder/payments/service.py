"""Makes a checkout, and says what a payment means. Knows no stores and no limits (007).

`compare` is the only place that can say "paid". It never believes a message: it gets what the
service itself has answered.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from store_builder.core.config import Settings
from store_builder.core.database import CheckoutData, Record
from store_builder.payments.base import (
    Coin,
    Order,
    PaymentsAway,
    PaymentService,
    PaymentsRefused,
    Seen,
)

logger = logging.getLogger(__name__)
MESSAGES = "/hooks/chainpayments"
STUCK = timedelta(minutes=1)  # making a page never takes that long
State = Literal["open", "seen", "short", "ended", "unclear", "paid"]
# Before anything was paid. What is not here is new to us, and never means "paid".
MEANS: dict[str, State] = {
    "pending": "open",
    "confirming": "seen",
    "underpaid": "short",
    "expired": "ended",
}


@dataclass(frozen=True)
class Verdict:
    state: State | None  # None: nothing that we know. Ask again.
    why: str = ""


def price(minor: int) -> Decimal:
    """From whole cents, without floating numbers."""
    return Decimal(minor).scaleb(-2)


def compare(checkout: Record, seen: Seen) -> Verdict:
    """FR-606. Paid only if every single part is what was agreed."""
    ours = seen.id == checkout["payment_id"] and seen.reference == str(checkout["_id"])
    if not seen.paid:
        if not ours:
            return Verdict(None)
        if seen.status == "expired_received":
            return Verdict("unclear", "late")
        return Verdict(MEANS.get(seen.status))
    due = Decimal(checkout["due"])
    checks = (
        (ours, "other_payment"),
        (seen.is_test == checkout["is_test"], "other_kind"),
        (seen.status in ("confirmed", "overpaid"), "unknown_state"),
        ((seen.chain, seen.token) == (checkout["chain"], checkout["token"]), "other_coin"),
        (seen.expected is not None and seen.expected == due, "other_amount"),
        (seen.received is not None and seen.received >= due, "less"),
    )
    for fits, why in checks:
        if not fits:
            return Verdict("unclear", why)
    return Verdict("paid")


def arrived(seen: Seen) -> Record:
    """What is kept of it."""
    fields: Record = {}
    if seen.received is not None:
        fields["received"] = f"{seen.received:f}"
    if seen.tx:
        fields["tx"] = seen.tx[:200]
    return fields


async def begin(
    data: CheckoutData,
    service: PaymentService,
    settings: Settings,
    account_id: UUID,
    plan: Record,
    coin: Coin,
) -> Record:
    """Raises PaymentsAway or PaymentsRefused. Then the owner can simply try again."""
    now = datetime.now(UTC)
    same = {"plan_id": plan["_id"], "price_minor": plan["price_minor"], "months": plan["months"]}
    same |= {"chain": coin[0], "token": coin[1], "limits": plan["limits"]}
    if "credits" in plan:
        same["credits"] = plan["credits"]
    for one in await data.of(account_id):
        still = one["state"] == "open" and one["expires_at"] > now
        if still and all(one.get(name) == value for name, value in same.items()):
            return one  # pressed twice, or in two windows
    await data.leave_open_one(account_id, now, now - STUCK)
    checkout: Record = {
        "_id": uuid4(),
        "account_id": account_id,
        **same,
        "name": plan["name"],
        "currency": plan["currency"],
        "is_test": service.is_test,
        "state": "new",
        "created_at": now,
        "updated_at": now,
    }
    await data.begin(checkout)  # DuplicateRecord: another window is faster in this moment
    order = Order(
        reference=str(checkout["_id"]),
        amount=price(plan["price_minor"]),
        coin=coin,
        message_url=_public(settings) + MESSAGES,
        back_url=f"{settings.workspace_origin}/account/plan",
    )
    try:
        made = await service.create(order)
    except (PaymentsAway, PaymentsRefused) as problem:
        await data.failed(checkout["_id"])
        about = {"checkout_id": checkout["_id"], "reason": str(problem)}
        logger.warning("no payment page", extra=about)
        raise
    fields = {
        "payment_id": made.id,
        "url": made.url,
        "due": f"{made.due:f}",
        "offset": f"{made.offset:f}",
        "expires_at": made.expires_at,
        "look_at": now + timedelta(minutes=1),
    }
    opened = await data.opened(checkout["_id"], fields)
    if opened is None:
        raise PaymentsAway("it was left in this moment")
    logger.info("payment page", extra={"checkout_id": checkout["_id"], "payment": made.id})
    return opened


def _public(settings: Settings) -> str:
    return settings.public_api_url.rstrip("/") or settings.workspace_origin
