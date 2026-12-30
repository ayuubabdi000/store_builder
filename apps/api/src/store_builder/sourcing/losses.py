"""The question before the owner sells something for less than it costs them (011, FR-1010).

Each place that saves a price asks here first. Whoever goes on sends back the sum of exactly the
losses that they have read, so nobody agrees to a loss that has grown in the meantime.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from store_builder.commerce.lowering import own_prices
from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError
from store_builder.sourcing.costs import (
    Amount,
    Numbers,
    after_code,
    least_asked,
    without_tax,
    worst,
)
from store_builder.sourcing.rates import rates_now

MOST = 300


async def numbers_of(store: StoreData) -> Numbers:
    said = await store.find_one("sourcing", {}) or {}
    selling = await store.find_one("selling", {}) or {}
    kilo: Amount | None = None
    if "kilo_minor" in said:
        kilo = said["kilo_minor"], said["kilo_currency"]
    return Numbers(
        rates=await rates_now(store.rates),
        tax=(selling.get("tax") or {}).get("rate", 0),
        margin=said.get("margin"),
        kilo=kilo,
        customs=said.get("customs"),
    )


async def by_product(
    store: StoreData, collection: str, products: Sequence[Record]
) -> dict[UUID, Record]:
    """`product_sources` or `product_costs`, by the ID of the product."""
    query = {"product_id": {"$in": [one["_id"] for one in products]}}
    return {one["product_id"]: one for one in await store.find(collection, query, limit=MOST)}


def price_changed(old: Record, new: Record) -> bool:
    """Whether the owner asks for something else than before."""
    free = old.get("tax_free", False), new.get("tax_free", False)
    return own_prices(old) != own_prices(new) or free[0] != free[1]


async def ask_before_loss(
    store: StoreData,
    products: Sequence[Record],
    *,
    helper: Record | None,
    agreed: int | None,
    code: Mapping[str, Any] | None = None,
) -> None:
    """`products` are as they would be saved. Raises unless none of them is sold with a loss, or
    the owner has agreed to all of it."""
    if not products:
        return
    now, numbers = datetime.now(UTC), await numbers_of(store)
    sources = await by_product(store, "product_sources", products)
    costs = await by_product(store, "product_costs", products)
    losses: list[Record] = []
    for product in products:
        asked = {
            key: least_asked(price, product.get("lowered"), now)
            for key, price in own_prices(product).items()
        }
        found = _loss(product, sources.get(product["_id"]), costs.get(product["_id"]), numbers,
                      asked, code)  # fmt: skip
        if found:
            losses.append(found)
    if not losses or (helper is None and agreed == sum(one["lost_minor"] for one in losses)):
        return
    if helper is not None:
        raise AppError(
            409,
            "below_cost_for_owner",
            "The owner has to look at this price first.",
            "Ask the owner of the store, or choose a higher price.",
            work_saved=True,
        )
    raise AppError(
        409,
        "below_cost",
        "You would lose money.",
        "Choose a higher price, or save it all the same.",
        work_saved=True,
        losses=losses,
    )


def _loss(
    product: Record,
    source: Record | None,
    own: Record | None,
    numbers: Numbers,
    asked: Mapping[UUID | None, int],
    code: Mapping[str, Any] | None,
) -> Record | None:
    tax = 0 if product.get("tax_free") else numbers.tax
    versions = product.get("variants") or [None]
    lost, pieces, chosen = 0, 1, None
    for version in versions:
        # Each version alone, because a code can turn around which one is the worst.
        alone = {**product, "variants": [version] if version else []}
        left = worst(alone, source, own, numbers, asked)
        paid, count = after_code(left.price, code) if code else (left.price, 1)
        less = left.costs.known * count - without_tax(paid, tax)
        if less > lost:
            lost, pieces, chosen = less, count, left.costs
    if chosen is None:
        return None
    return {
        "product_id": str(product["_id"]),
        "name": product["name"],
        "currency": product["currency"],
        "lost_minor": lost,
        "pieces": pieces,
        "complete": chosen.complete,
        "rate_day": chosen.rate_day,
    }
