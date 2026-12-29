"""The orders of one device in one store, without an account (005, FR-449).

A cookie holds the private links, and nothing is saved on the server. No script can read it, and the
store's own program never gets it. Each link is checked again whenever the list is shown.
"""

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping
from uuid import UUID

from fastapi import Request, Response

from store_builder.core.config import Settings
from store_builder.core.database import Record, StoreData
from store_builder.shopping.links import link_of, order_of

ORDERS = "__Host-orders"  # browsers accept this name only from this exact address
MOST = 20
LASTS = 180 * 24 * 60 * 60  # seconds


def _links(request: Request) -> list[str]:
    return request.cookies.get(ORDERS, "")[: MOST * 44].split(".")[:MOST]


async def orders_here(
    settings: Settings, store: StoreData, request: Request
) -> list[tuple[str, Record]]:
    """The newest first. What is not from this store, or was changed, is left out."""
    ids = {order_of(settings, store.store_id, one): one for one in _links(request)}
    wanted = [one for one in ids if one is not None]
    if not wanted:
        return []
    query = {"_id": {"$in": wanted}, "is_test": False}
    found = await store.find("orders", query, sort=[("number", -1)], limit=MOST)
    return [(ids[one["_id"]], one) for one in found]


def remember(
    settings: Settings, store: StoreData, request: Request, response: Response, order: Record
) -> Response:
    """Adds an order that was placed on this device. The oldest one falls out."""
    new = link_of(settings, store.store_id, order["_id"])
    links = [new, *(one for one in _links(request) if one and one != new)][:MOST]
    response.set_cookie(
        ORDERS, ".".join(links), max_age=LASTS, httponly=True, secure=True, samesite="strict",
        path="/",
    )  # fmt: skip
    return response


def forget(response: Response) -> Response:
    """The orders themselves stay."""
    response.delete_cookie(ORDERS, path="/", secure=True, httponly=True, samesite="strict")
    return response


# The shopper's details, only after their own choice (006, FR-526)

DETAILS = "__Host-details"
KEPT = ("name", "phone", "way", "address", "email", "pay", "company", "tax_number")
MOST_LETTERS = 3_500  # browsers drop a cookie that is much longer


def _sealed(settings: Settings, store_id: UUID, text: bytes) -> str:
    """So that nothing that somebody else wrote into a browser is ever filled in."""
    secret = settings.preview_signing_secret.get_secret_value().encode()
    seal = hmac.digest(secret, b"details " + store_id.bytes + text, hashlib.sha256)[:16]
    return base64.urlsafe_b64encode(seal + text).decode()


def keep_details(
    settings: Settings, store: StoreData, response: Response, given: Mapping[str, str]
) -> None:
    """Only on the device, and only for this store. The server keeps nothing for it."""
    kept = {name: given[name] for name in KEPT if given.get(name)}
    text = json.dumps(kept, ensure_ascii=False, separators=(",", ":")).encode()
    value = _sealed(settings, store.store_id, text)
    if len(value) <= MOST_LETTERS:
        response.set_cookie(
            DETAILS, value, max_age=LASTS, httponly=True, secure=True, samesite="strict", path="/"
        )


def kept_details(settings: Settings, store: StoreData, request: Request) -> dict[str, str]:
    value = request.cookies.get(DETAILS, "")
    if not value or len(value) > MOST_LETTERS:
        return {}
    try:
        whole = base64.b64decode(value, altchars=b"-_", validate=True)
        right = _sealed(settings, store.store_id, whole[16:])
        if not hmac.compare_digest(value.encode(), right.encode()):
            return {}
        found = json.loads(whole[16:])
    except ValueError:
        return {}
    return {name: str(found[name]) for name in KEPT if name in found}


def forget_details(response: Response) -> Response:
    response.delete_cookie(DETAILS, path="/", secure=True, httponly=True, samesite="strict")
    return response
