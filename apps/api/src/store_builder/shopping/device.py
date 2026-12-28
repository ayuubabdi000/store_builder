"""The orders of one device in one store, without an account (005, FR-449).

A cookie holds the private links, and nothing is saved on the server. No script can read it, and the
store's own program never gets it. Each link is checked again whenever the list is shown.
"""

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
