"""Making orders: tests (003, FR-038 to FR-040), and real ones (005, FR-408 to FR-414).

Nothing here can take a payment. A real order only names whom the shopper pays.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

from pydantic import BaseModel, Field

from store_builder.agents.schemas import Line, Strict
from store_builder.auth.routes import Email
from store_builder.commerce.carts import CartView, describe, find_cart
from store_builder.commerce.selling import takes
from store_builder.commerce.stock import pieces_of, taking
from store_builder.core.database import (
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Language,
    Record,
    StoreData,
    Tell,
)
from store_builder.core.errors import AppError
from store_builder.core.events import new_event

DETAILS_LAST = timedelta(days=30)  # a shopper's name and email address (platform.md)
OPEN_LASTS = timedelta(days=180)  # the same for a real order that nobody ever ends
TRIES = 8


class Customer(BaseModel):
    """Other fields, such as a price or a total, are ignored."""

    name: Annotated[Line, Field(min_length=1, max_length=80)]
    email: Email
    price_check: str = Field(max_length=64)  # of the cart that the shopper saw


@dataclass(frozen=True)
class Buyer:
    """Everything that a real order needs besides the cart. All of it was checked before."""

    name: str
    phone: str
    email: str  # empty if the shopper wants no messages
    address: str  # empty for collecting
    delivery: Record  # copies of what the shopper chose, as it is now
    payment: Record
    language: Language
    pay_hours: int
    return_days: int


class OrderLine(Strict):
    product_name: str
    variant_label: str
    unit_price_minor: int
    quantity: int
    line_total_minor: int


class OrderView(Strict):
    """The confirmation. It repeats no personal details, and there is no way to look it up."""

    number: int
    is_test: bool
    currency: str
    items: list[OrderLine]
    total_minor: int
    created_at: datetime


def order_lines(order: Record) -> list[OrderLine]:
    return [
        OrderLine(**{name: item[name] for name in OrderLine.model_fields})
        for item in order["items"]
    ]


def _view(order: Record) -> OrderView:
    same = ("number", "is_test", "currency", "total_minor", "created_at")
    return OrderView(items=order_lines(order), **{name: order[name] for name in same})


def _record(cart: Record, seen: CartView, number: int) -> Record:
    """What every order has."""
    now = datetime.now(UTC)
    now = now.replace(microsecond=now.microsecond // 1000 * 1000)  # as exact as the database
    return {
        "_id": uuid4(),
        "cart_id": cart["_id"],
        "number": number,
        "currency": seen.currency,
        # Copied, so that a later change of a product does not change the order.
        "items": [
            {
                "product_id": line.product_id,
                "variant_id": line.variant_id,
                "product_name": line.name,
                "variant_label": line.label,
                "unit_price_minor": line.unit_price_minor,
                "quantity": line.quantity,
                "line_total_minor": line.line_total_minor,
            }
            for line in seen.items
        ],
        "total_minor": seen.total_minor,
        "created_at": now,
        "state": "new",
        "revision": 1,
    }


def _test(order: Record, customer: Customer) -> Record:
    return {
        **order,
        "is_test": True,
        "customer_name": customer.name,
        "customer_email": customer.email,
        "details_until": order["created_at"] + DETAILS_LAST,
    }


def _real(order: Record, buyer: Buyer) -> Record:
    now, cash = order["created_at"], buyer.payment["kind"] == "cash"
    step = "to_deliver" if cash else "to_pay"
    return {
        **order,
        "is_test": False,
        "customer_name": buyer.name,
        "customer_email": buyer.email or None,
        "customer_phone": buyer.phone,
        "customer_address": buyer.address or None,
        "details_until": now + OPEN_LASTS,
        "language": buyer.language,
        "delivery": buyer.delivery,
        "payment": buyer.payment,
        "return_days": buyer.return_days,
        "goods_minor": order["total_minor"],
        "total_minor": order["total_minor"] + buyer.delivery["price_minor"],
        "step": step,
        "steps": [{"step": step, "at": now, "by": "shopper", "note": ""}],
        **({} if cash else {"pay_until": now + timedelta(hours=buyer.pay_hours)}),
    }


def _events(order: Record) -> list[Record]:
    if order["is_test"]:
        return []
    after = order["step"]
    return [new_event("order.step", number=order["number"], before=None, after=after, by="shopper")]


def _messages(order: Record) -> list[Tell]:
    wanted = not order["is_test"] and order["customer_email"]
    return [Tell(order["_id"], order["step"])] if wanted else []


async def _not_available(store: StoreData, seen: CartView) -> AppError:
    pieces = await pieces_of(store, [line.product_id for line in seen.items])
    gone: list[tuple[str, int]] = []
    few: list[tuple[str, int]] = []
    for line in seen.items:
        left = pieces.get((line.product_id, line.variant_id), 0)
        if not line.available:
            (few if 0 < left < line.quantity else gone).append((line.name, left))
    words = [f"Only {left} left of {name[:100]}." for name, left in few[:3]]
    if gone:
        words.insert(0, f"Not available any more: {', '.join(name for name, _ in gone)[:300]}.")
    return AppError(
        409,
        "not_available",
        " ".join(words),
        "Remove it from your cart, then order again." if gone else "Take fewer, then order again.",
        work_saved=True,
    )


async def place_order(store: StoreData, token: str | None, customer: Customer) -> OrderView:
    """A test order."""
    if await takes(store) != "tests":
        raise AppError(
            409,
            "real_store",
            "This store takes no test orders.",
            "Load the page again, then order from your cart.",
            work_saved=True,
        )
    return _view(await _place(store, token, customer.price_check, lambda o: _test(o, customer)))


async def place_real_order(
    store: StoreData, token: str | None, price_check: str, buyer: Buyer
) -> Record:
    """The caller has made sure that this store takes real orders."""
    return await _place(store, token, price_check, lambda order: _real(order, buyer))


async def _place(
    store: StoreData, token: str | None, price_check: str, complete: Callable[[Record], Record]
) -> Record:
    """Makes one order from a cart, however often this is asked."""
    for _ in range(TRIES):
        cart = await find_cart(store, token)
        if cart and cart["status"] == "ordered":
            order = await store.find_one("orders", {"cart_id": cart["_id"]})
            if order:
                return order
        if cart is None or not cart["items"]:
            raise AppError(409, "cart_empty", "Your cart is empty.", "Add a product first.")
        seen = await describe(store, cart["items"])
        if not seen.can_order:
            raise await _not_available(store, seen)
        if seen.price_check != price_check:
            raise AppError(
                409,
                "cart_changed",
                "Something in your cart changed.",
                "Look at the new prices, then order again if you agree.",
                work_saved=True,
            )
        last = await store.find("orders", {}, sort=[("number", -1)], limit=1)
        order = complete(_record(cart, seen, last[0]["number"] + 1 if last else 1))
        # Remembered, so that canceling returns exactly these.
        pieces = await pieces_of(store, [line.product_id for line in seen.items])
        taken = [
            {name: item[name] for name in ("product_id", "variant_id", "quantity")}
            for item in order["items"]
            if (item["product_id"], item["variant_id"]) in pieces
        ]
        if taken:
            order["stock_taken"] = taken
        same = {"_id": cart["_id"], "status": "open", "revision": cart["revision"]}
        try:
            # All together or nothing: one cart never makes two orders, and no piece is sold twice.
            await store.save_together(
                Change("carts", same, {"$set": {"status": "ordered"}}, required=True),
                *taking(taken),
                Insert("orders", [order]),
                Insert("events", _events(order)),
                *_messages(order),
            )
        except (ConditionFailed, DuplicateRecord):
            continue  # another one took this number, or the last piece. Look again.
        return order
    raise AppError(
        503, "busy", "Many people are ordering now.", "Try again in a moment.", work_saved=True
    )
