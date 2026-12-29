"""Codes for discounts, such as "EID10" (006, FR-510).

A use is counted together with the order, so the last one is never given twice. An order that is
canceled gives its use back. Test orders try a code without using it up.
"""

import hashlib
import hmac
import re
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from store_builder.core.config import Settings
from store_builder.core.database import Change, Insert, Record, Remove, StoreData

WORD = re.compile(r"[A-Z0-9]{3,20}")
KEPT = timedelta(days=30)  # the fingerprints of phone numbers, after a code has ended
Trouble = Literal[
    "code_unknown", "code_not_yet", "code_over", "code_used_up", "code_too_little", "code_once"
]


def plain_word(typed: str) -> str:
    """Small letters and spaces make no difference."""
    return re.sub(r"\s", "", typed).upper()


def phone_print(settings: Settings, store_id: UUID, phone: str) -> bytes:
    """Recognizes a number without keeping it."""
    key = settings.preview_signing_secret.get_secret_value().encode()
    return hmac.new(key, b"code\n" + store_id.bytes + phone.encode(), hashlib.sha256).digest()


async def find_code(store: StoreData, word: str) -> Record | None:
    return await store.find_one("codes", {"word": word}) if WORD.fullmatch(word) else None


async def trouble_with(
    store: StoreData, code: Record | None, goods: int, phone: bytes | None, now: datetime
) -> Trouble | None:
    """Why a code does not count now. A code that is switched off looks like none at all."""
    if code is None or not code["on"]:
        return "code_unknown"
    if now < code["begins"]:
        return "code_not_yet"
    if now >= code["ends"]:
        return "code_over"
    if code["most_uses"] is not None and code["used"] >= code["most_uses"]:
        return "code_used_up"
    if goods < code["smallest_minor"]:
        return "code_too_little"
    if code["once_each"] and phone:
        used = {"code_id": code["_id"], "phone": phone}
        if await store.find_one("code_uses", used):
            return "code_once"
    return None


def using(code: Record, order_id: UUID, phone: bytes) -> list[Change | Insert]:
    """Nothing is saved if the code has changed, or if somebody else took its last use."""
    same: Record = {"_id": code["_id"], "revision": code["revision"], "on": True}
    if code["most_uses"] is not None:
        same["used"] = {"$lt": code["most_uses"]}
    use = {
        "_id": uuid4(),
        "code_id": code["_id"],
        "order_id": order_id,
        "until": code["ends"] + KEPT,
        **({"phone": phone} if code["once_each"] else {}),
    }
    return [Change("codes", same, {"$inc": {"used": 1}}, required=True), Insert("code_uses", [use])]


def giving_back(order: Record) -> list[Change | Remove]:
    """After an order was canceled."""
    if "discount" not in order:
        return []
    return [
        Change(
            "codes",
            {"_id": order["discount"]["code_id"], "used": {"$gt": 0}},
            {"$inc": {"used": -1}},
        ),
        Remove("code_uses", {"order_id": order["_id"]}),
    ]


def using_again(order: Record) -> list[Change]:
    """For an order that was canceled, and goes on after all. Its price stays as promised."""
    if "discount" not in order:
        return []
    return [Change("codes", {"_id": order["discount"]["code_id"]}, {"$inc": {"used": 1}})]


def now_utc() -> datetime:
    return datetime.now(UTC)
