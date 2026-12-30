"""Shopping carts (FR-037, FR-038).

A cart remembers products and quantities, never a price. Everything that a shopper sees or orders
is calculated from the store's products at that moment.
"""

import hashlib
import json
import secrets
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from store_builder.agents.schemas import Strict
from store_builder.auth.service import hash_token
from store_builder.commerce.codes import Trouble, find_code, now_utc, plain_word, trouble_with
from store_builder.commerce.lowering import asked
from store_builder.commerce.selling import is_real, ways
from store_builder.commerce.stock import Pieces, enough, pieces_of
from store_builder.commerce.storefront_routes import SOLD, PublicImage, public_product
from store_builder.commerce.sums import Item, Sums, add_up
from store_builder.core.database import DuplicateRecord, Record, StoreData
from store_builder.core.errors import AppError

LASTS = timedelta(days=7)
MOST_OF_ONE = 20
MOST_LINES = 100
Items = list[Record]


class Wish(BaseModel):
    """What a shopper wants. Other fields, such as a price, are ignored."""

    product_id: UUID
    variant_id: UUID | None = None
    quantity: int = Field(ge=1, le=MOST_OF_ONE)
    add: bool = False  # on top of what is in the cart, instead of replacing it


class CartLine(Strict):
    product_id: UUID
    variant_id: UUID | None
    slug: str
    name: str
    label: str  # the chosen size, color, and so on
    image: PublicImage
    unit_price_minor: int  # what one costs now
    usual_unit_minor: int | None = None  # before it was lowered
    quantity: int
    line_total_minor: int
    available: bool
    left: int | None = None  # how many there are, only if the shopper wants more than that


class CartView(Strict):
    items: list[CartLine]
    count: int
    currency: str
    goods_minor: int = 0  # of everything that can be ordered
    discount_minor: int = 0  # what the code takes off
    total_minor: int  # without the delivery
    code: str | None = None
    code_trouble: Trouble | None = None  # why the code does not count
    code_missing_minor: int | None = None  # how much is missing for it
    can_order: bool
    price_check: str  # names exactly what the shopper sees
    # What getting the products costs, by area, only in a store with real orders.
    delivery_from_minor: int | None = None
    delivery_to_minor: int | None = None
    collect: bool = False


EMPTY = CartView(
    items=[], count=0, currency="", total_minor=0, can_order=False, price_check="empty"
)


@dataclass(frozen=True)
class Cart:
    record: Record
    token: str


def _now() -> datetime:
    return datetime.now(UTC)


async def find_cart(store: StoreData, token: str | None) -> Record | None:
    """Also one that was ordered, so that ordering it again can be answered."""
    if not token:
        return None
    query = {"token_hash": hash_token(token), "expires_at": {"$gt": _now()}}
    return await store.find_one("carts", query)


def _find_variant(product: Record, variant_id: UUID | None) -> Record | None:
    return next((v for v in product.get("variants", []) if v["id"] == variant_id), None)


def _line(product: Record, item: Record, pieces: Pieces) -> CartLine:
    """One line at the current price. It is unavailable if the exact choice cannot be bought."""
    variants, chosen = product.get("variants", []), _find_variant(product, item["variant_id"])
    fits = chosen is not None if variants else item["variant_id"] is None
    offered = [product["availability"], *([chosen["availability"]] if chosen else [])]
    price = asked(product)[chosen["id"] if chosen else None]
    shown = public_product(product)
    offered_now = (
        fits
        and product["status"] == "approved"
        and "held" not in product
        and all(one == "available" for one in offered)
    )
    there = enough(pieces, product["_id"], item["variant_id"], item["quantity"])
    left = pieces.get((product["_id"], item["variant_id"]), 0)
    return CartLine(
        product_id=product["_id"],
        variant_id=item["variant_id"],
        slug=shown.slug,
        name=shown.name,
        label=", ".join(chosen["choices"].values()) if chosen else "",
        image=shown.image,
        unit_price_minor=price.now,
        usual_unit_minor=price.usual,
        quantity=item["quantity"],
        line_total_minor=price.now * item["quantity"],
        available=offered_now and there,
        left=left if offered_now and not there and left else None,
    )


@dataclass(frozen=True)
class Seen:
    """A cart as it is now, and the code that counts for it."""

    view: CartView
    sums: Sums | None = None
    code: Record | None = None
    tax_free: frozenset[UUID] = frozenset()  # products
    tax_rate: int = 0


async def describe(store: StoreData, items: Sequence[Record], word: str | None = None) -> CartView:
    return (await look_at(store, items, word)).view


async def look_at(
    store: StoreData, items: Sequence[Record], word: str | None = None, phone: bytes | None = None
) -> Seen:
    """The cart as it is now. A product that was removed stays visible as unavailable.

    `phone` is the fingerprint of a number, for codes that work once for each.
    """
    if not items:
        return Seen(EMPTY)
    wanted = {"_id": {"$in": [item["product_id"] for item in items]}}
    products = {p["_id"]: p for p in await store.find("products", wanted, limit=MOST_LINES)}
    pieces = await pieces_of(store, products)
    lines = [
        _line(products[item["product_id"]], item, pieces)
        for item in items
        if item["product_id"] in products
    ]
    if not lines:
        return Seen(EMPTY)
    there = [line for line in lines if line.available]
    goods = add_up([Item(line.unit_price_minor, line.quantity) for line in there])
    code = trouble = None
    if word:
        code = await find_code(store, word)
        trouble = await trouble_with(store, code, goods.goods, phone, now_utc())
    counts = code if code and trouble is None else None
    sums = add_up([Item(line.unit_price_minor, line.quantity) for line in there], counts)
    less = code["smallest_minor"] - goods.goods if code else 0
    seen: list[object] = [line.model_dump(mode="json", exclude={"image", "slug"}) for line in lines]
    if counts:
        seen.append([word, sums.discount])
    currency = str(products[lines[0].product_id]["currency"])
    selling = await ways(store) if is_real(await store.about()) else None
    free = frozenset(key for key, one in products.items() if one.get("tax_free"))
    rate = (selling or {}).get("tax", {}).get("rate", 0)
    prices = [area["price_minor"] for area in selling["areas"]] if selling else []
    view = CartView(
        items=lines,
        count=sum(line.quantity for line in lines),
        currency=currency,
        goods_minor=sums.goods,
        discount_minor=sums.discount,
        total_minor=sums.total,
        code=word,
        code_trouble=trouble,
        code_missing_minor=less if trouble == "code_too_little" else None,
        can_order=all(line.available for line in lines),
        price_check=hashlib.sha256(json.dumps([currency, seen]).encode()).hexdigest(),
        delivery_from_minor=min(prices, default=None),
        delivery_to_minor=max(prices, default=None),
        collect=bool(selling and selling["collect"]["on"]),
    )
    return Seen(view, sums, counts, free, rate)


async def read_cart(store: StoreData, token: str | None) -> CartView:
    cart = await find_cart(store, token)
    if cart is None or cart["status"] != "open":
        return EMPTY
    return await describe(store, cart["items"], cart.get("code"))


SAYS: dict[Trouble, tuple[str, str]] = {
    "code_unknown": ("This store has no such code.", "Look at each letter again."),
    "code_not_yet": ("This code does not work yet.", "Try again when it has begun."),
    "code_over": ("This code is over.", "You can order without it."),
    "code_used_up": ("This code was used as often as it could be.", "You can order without it."),
    "code_too_little": ("Your cart is too small for this code.", "Add something, then try again."),
    "code_once": ("This code was used with your number already.", "You can order without it."),
}


async def set_code(store: StoreData, token: str | None, typed: str) -> CartView:
    """An empty word takes the code away. A code that does not count changes nothing."""
    word = plain_word(typed)
    for _ in range(8):
        cart = await find_cart(store, token)
        if cart is None or cart["status"] != "open" or not cart["items"]:
            raise AppError(409, "cart_empty", "Your cart is empty.", "Add a product first.")
        view = await describe(store, cart["items"], word or None)
        if view.code_trouble:
            message, next_action = SAYS[view.code_trouble]
            fields = {"code": message}
            raise AppError(409, view.code_trouble, message, next_action, fields=fields)
        same = {"_id": cart["_id"], "status": "open", "revision": cart["revision"]}
        change = {"$set": {"code": word}} if word else {"$unset": {"code": ""}}
        if await store.update_one("carts", same, {**change, "$inc": {"revision": 1}}):
            return view
    raise DuplicateRecord("carts")


def _is(item: Record, product_id: UUID, variant_id: UUID | None) -> bool:
    return (item["product_id"], item["variant_id"]) == (product_id, variant_id)


async def _change(store: StoreData, token: str | None, edit: Callable[[Items], Items]) -> Cart:
    """Changes an open cart, or starts one. Two changes at once are both kept."""
    for _ in range(8):
        cart = await find_cart(store, token)
        now = _now()
        if cart is None or cart["status"] != "open" or token is None:
            token = secrets.token_urlsafe(32)
            record: Record = {
                "_id": uuid4(),
                "token_hash": hash_token(token),
                "status": "open",
                "revision": 1,
                "items": edit([]),
                "created_at": now,
                "expires_at": now + LASTS,
            }
            await store.insert("carts", record)
            return Cart(record, token)
        same = {"_id": cart["_id"], "status": "open", "revision": cart["revision"]}
        fields = {"items": edit(cart["items"]), "expires_at": now + LASTS}
        changed = await store.update_one("carts", same, {"$set": fields, "$inc": {"revision": 1}})
        if changed is not None:
            return Cart(changed, token)
    raise DuplicateRecord("carts")


async def put_item(store: StoreData, token: str | None, wish: Wish) -> Cart:
    product = await store.find_one("products", {**SOLD, "_id": wish.product_id})
    item = {"product_id": wish.product_id, "variant_id": wish.variant_id, "quantity": 1}
    pieces = await pieces_of(store, [wish.product_id])
    if product is None or not _line(product, item, pieces).available:
        raise AppError(
            409,
            "not_available",
            "This is not available now.",
            "Choose another one.",
        )

    def edit(items: Items) -> Items:
        old = next((i for i in items if _is(i, wish.product_id, wish.variant_id)), None)
        quantity = wish.quantity + (old["quantity"] if old and wish.add else 0)
        quantity = min(quantity, MOST_OF_ONE)
        if not enough(pieces, wish.product_id, wish.variant_id, quantity):
            left = pieces[wish.product_id, wish.variant_id]
            raise AppError(409, "not_available", f"Only {left} left.", "Choose fewer.")
        new = {**item, "quantity": quantity}
        if old:
            return [new if i is old else i for i in items]
        if len(items) >= MOST_LINES:
            raise AppError(409, "cart_full", "Your cart is full.", "Remove something first.")
        return [*items, new]

    return await _change(store, token, edit)


async def remove_item(
    store: StoreData, token: str | None, product_id: UUID, variant_id: UUID | None
) -> None:
    cart = await find_cart(store, token)
    if cart and cart["status"] == "open":
        await _change(
            store, token, lambda items: [i for i in items if not _is(i, product_id, variant_id)]
        )
