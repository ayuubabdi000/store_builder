"""The cart and test orders at a published store's own address, under /shop-api.

The program that shows stores answers these itself. They never reach the store's own code, so it
sees no cart key, name, or email address. Only a published store has them, so a preview does not.
"""

import re
from collections.abc import Awaitable, Callable
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Request, Response

from store_builder.commerce import carts
from store_builder.commerce.carts import CartView, Wish
from store_builder.commerce.orders import Customer, OrderView, place_order
from store_builder.core.config import Settings
from store_builder.core.database import HostedData, StoreData
from store_builder.core.errors import AppError, error_response, not_found
from store_builder.core.limits import MOST_PER_CLIENT, MOST_PER_STORE, Counter, visitor_of

PREFIX = "/shop-api"
COOKIE = "__Host-cart"  # browsers accept this name only from this exact address
MOST_BYTES = 5_000
# A minute, for one store.
MOST_CHANGES = 600
MOST_ORDERS = 30
# A minute, for one visitor. Many people can share one address on mobile networks.
MOST_CHANGES_OF_ONE = 200
MOST_ORDERS_OF_ONE = 10


def remember_cart(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(carts.LASTS.total_seconds()),
        httponly=True,
        secure=True,
        samesite="strict",
        path="/",
    )


def protect_shop_api(app: FastAPI, settings: Settings) -> None:
    """Refuses requests that other websites, or programs without an address, could send."""
    scheme = urlsplit(settings.shops_origin).scheme

    @app.middleware("http")
    async def protect(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if not request.url.path.startswith(PREFIX + "/"):
            return await call_next(request)
        problem = None
        if request.method != "GET":
            own = f"{scheme}://{request.headers.get('host', '')}"
            size = request.headers.get("content-length", "0")
            if request.headers.get("origin") != own:
                problem = AppError(
                    403,
                    "wrong_origin",
                    "That request did not come from this store.",
                    "Open the store and try again.",
                )
            elif (
                "transfer-encoding" in request.headers
                or not re.fullmatch(r"\d{1,9}", size)
                or int(size) > MOST_BYTES
            ):
                problem = AppError(413, "too_large", "That is too long.", "Use shorter text.")
        response = error_response(problem) if problem else await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


def shop_routes(settings: Settings, visits: Counter) -> APIRouter:
    router = APIRouter(prefix=PREFIX, tags=["shop"])
    base = re.escape(urlsplit(settings.shops_origin).netloc)
    address = re.compile(rf"([a-z0-9-]{{1,63}})\.{base}")

    async def visited(request: Request) -> StoreData:
        host = address.fullmatch(request.headers.get("host", ""))
        hosted: HostedData = request.app.state.hosted
        store = await hosted.open_shop(host[1]) if host else None
        if host is None or store is None:
            raise not_found()
        kinds = [("cart", MOST_PER_CLIENT, MOST_PER_STORE)]
        if request.method != "GET":
            kinds.append(("change", MOST_CHANGES_OF_ONE, MOST_CHANGES))
        if request.method == "POST":
            kinds.append(("order", MOST_ORDERS_OF_ONE, MOST_ORDERS))
        limits = [(f"{kind} {host[1]}", most) for kind, _, most in kinds]
        # The visitor comes first, so that a refused one cannot use up what the store has.
        if visitor := visitor_of(request):
            limits = [(f"{kind} of {visitor}", most) for kind, most, _ in kinds] + limits
        if not all(visits.allows(name, most) for name, most in limits):
            raise AppError(
                429, "too_many_visits", "This store is very busy.", "Try again in a minute."
            )
        return store

    Shop = Annotated[StoreData, Depends(visited)]

    @router.get("/cart")
    async def read(store: Shop, request: Request) -> CartView:
        return await carts.read_cart(store, request.cookies.get(COOKIE))

    @router.put("/cart/items")
    async def put(wish: Wish, store: Shop, request: Request, response: Response) -> CartView:
        cart = await carts.put_item(store, request.cookies.get(COOKIE), wish)
        remember_cart(response, cart.token)
        return await carts.describe(store, cart.record["items"])

    @router.delete("/cart/items")
    async def remove(
        store: Shop, request: Request, product_id: UUID, variant_id: UUID | None = None
    ) -> CartView:
        token = request.cookies.get(COOKIE)
        await carts.remove_item(store, token, product_id, variant_id)
        return await carts.read_cart(store, token)

    @router.post("/orders", status_code=201)
    async def order(customer: Customer, store: Shop, request: Request) -> OrderView:
        return await place_order(store, request.cookies.get(COOKIE), customer)

    return router
