"""Making orders: tests (003, FR-038 to FR-040), and real ones (005, FR-408 to FR-414).

Nothing here can take a payment. A real order only names whom the shopper pays.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4
from weakref import WeakValueDictionary

from pydantic import BaseModel, Field

from store_builder.agents.schemas import Line, Strict
from store_builder.auth.routes import Email
from store_builder.commerce.carts import CartView, Seen, find_cart, look_at
from store_builder.commerce.codes import using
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
    TellPeople,
    TellStock,
)
from store_builder.core.errors import AppError
from store_builder.core.events import new_event

DETAILS_LAST = timedelta(days=30)  # a shopper's name and email address (platform.md)
OPEN_LASTS = timedelta(days=180)  # the same for a real order that nobody ever ends
TRIES = 8
_one_by_one: WeakValueDictionary[UUID, asyncio.Lock] = WeakValueDictionary()  # for each store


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
    company: Record | None = None  # its name and tax number, for the receipt
    phone_print: bytes = b""  # for codes that work once for each number


class OrderLine(Strict):
    product_name: str
    variant_label: str
    unit_price_minor: int
    quantity: int
    line_total_minor: int
    usual_minor: int | None = None  # what one cost before it was lowered
    discount_minor: int = 0  # the part of the code's discount


class OrderView(Strict):
    """The confirmation. It repeats no personal details, and there is no way to look it up."""

    number: int
    is_test: bool
    currency: str
    items: list[OrderLine]
    code: str | None = None
    discount_minor: int = 0
    total_minor: int
    created_at: datetime


def order_lines(order: Record) -> list[OrderLine]:
    return [
        OrderLine(**{name: item[name] for name in OrderLine.model_fields if name in item})
        for item in order["items"]
    ]


def _view(order: Record) -> OrderView:
    same = ("number", "is_test", "currency", "total_minor", "created_at")
    return OrderView(
        items=order_lines(order),
        code=code_of(order),
        discount_minor=discount_of(order),
        **{name: order[name] for name in same},
    )


def code_of(order: Record) -> str | None:
    return order["discount"]["word"] if "discount" in order else None


def discount_of(order: Record) -> int:
    return int(order.get("discount", {}).get("minor", 0))


def _record(cart: Record, looked: Seen, number: int) -> Record:
    """What every order has."""
    seen, code = looked.view, looked.code
    shares = looked.sums.shares if looked.sums and code else [0] * len(seen.items)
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
                **({"usual_minor": line.usual_unit_minor} if line.usual_unit_minor else {}),
                **({"discount_minor": less} if less else {}),
                **({"tax_free": True} if line.product_id in looked.tax_free else {}),
            }
            for line, less in zip(seen.items, shares, strict=True)
        ],
        **(
            {
                "discount": {
                    "word": code["word"],
                    "code_id": code["_id"],
                    "minor": seen.discount_minor,
                }
            }
            if code
            else {}
        ),
        "total_minor": seen.total_minor,
        "created_at": now,
        "state": "new",
        "revision": 1,
        **({"tax_rate": looked.tax_rate} if looked.tax_rate else {}),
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
        **({"company": buyer.company} if buyer.company else {}),
        "goods_minor": order["total_minor"] + discount_of(order),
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


def _messages(order: Record) -> list[Tell | TellPeople]:
    """To the shopper, if they want it, and to everybody who works with orders."""
    if order["is_test"]:
        return []
    shopper = [Tell(order["_id"], order["step"])] if order["customer_email"] else []
    return [*shopper, TellPeople(order["_id"], order["created_at"])]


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
    kind = await takes(store)
    if kind == "example":
        raise AppError(409, "example", "This store is an example.", "Nothing can be ordered here.")
    if kind != "tests":
        raise AppError(
            409,
            "real_store",
            "This store takes no test orders.",
            "Load the page again, then order from your cart.",
            work_saved=True,
        )
    order = await _place(store, token, customer.price_check, lambda o: _test(o, customer), None)
    return _view(order)


async def place_real_order(
    store: StoreData, token: str | None, price_check: str, buyer: Buyer
) -> Record:
    """The caller has made sure that this store takes real orders."""
    return await _place(
        store, token, price_check, lambda order: _real(order, buyer), buyer.phone_print
    )


async def _place(
    store: StoreData,
    token: str | None,
    price_check: str,
    complete: Callable[[Record], Record],
    phone: bytes | None,
) -> Record:
    """Orders of one store take their numbers one after the other. Without waiting for each other,
    many at the same moment would all try the same number, and some would give up."""
    async with _one_by_one.setdefault(store.store_id, asyncio.Lock()):
        return await _place_now(store, token, price_check, complete, phone)


async def _place_now(
    store: StoreData,
    token: str | None,
    price_check: str,
    complete: Callable[[Record], Record],
    phone: bytes | None,
) -> Record:
    """Makes one order from a cart, however often this is asked. Without `phone`, it is a test."""
    for _ in range(TRIES):
        cart = await find_cart(store, token)
        if cart and cart["status"] == "ordered":
            order = await store.find_one("orders", {"cart_id": cart["_id"]})
            if order:
                return order
        if cart is None or not cart["items"]:
            raise AppError(409, "cart_empty", "Your cart is empty.", "Add a product first.")
        looked = await look_at(store, cart["items"], cart.get("code"), phone)
        seen = looked.view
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
        order = complete(_record(cart, looked, last[0]["number"] + 1 if last else 1))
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
                *(using(looked.code, order["_id"], phone) if looked.code and phone else []),
                Insert("orders", [order]),
                Insert("events", _events(order)),
                *_messages(order),
                *([TellStock()] if taken and not order["is_test"] else []),
            )
        except (ConditionFailed, DuplicateRecord):
            continue  # another one took this number, or the last piece. Look again.
        return order
    raise AppError(
        503, "busy", "Many people are ordering now.", "Try again in a moment.", work_saved=True
    )
