"""How many pieces a store has (FR-212 to FR-217).

No record for a product, or for one of its versions, means that it is not counted. This is the only
place that decides whether enough pieces are left. Shoppers never see a number, unless they ask for
more than there are.
"""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from store_builder.core.database import Change, Record, StoreData

Pieces = Mapping[tuple[UUID, UUID | None], int]
Level = Literal["not_counted", "sold_out", "low", "enough"]
MOST_PIECES = 99_999
LOW = 3
MOST_RECORDS = 100 * 50  # products, and versions of each
NOTHING_COUNTED: Pieces = {}


async def pieces_of(store: StoreData, products: Iterable[UUID] | None = None) -> Pieces:
    query = {} if products is None else {"product_id": {"$in": list(products)}}
    found = await store.find("stock", query, limit=MOST_RECORDS)
    return {(one["product_id"], one["variant_id"]): one["quantity"] for one in found}


def level_of(pieces: int | None) -> Level:
    if pieces is None:
        return "not_counted"
    return "sold_out" if pieces == 0 else "low" if pieces <= LOW else "enough"


def lines_of(product: Record) -> list[UUID | None]:
    """What is counted: each version, or the product itself if it has none."""
    return [variant["id"] for variant in product.get("variants", [])] or [None]


def enough(pieces: Pieces, product_id: UUID, variant_id: UUID | None, wanted: int = 1) -> bool:
    left = pieces.get((product_id, variant_id))
    return left is None or left >= wanted


async def levels(store: StoreData) -> list[tuple[Record, list[tuple[UUID | None, int]]]]:
    """Each product of which something is low or sold out, with these versions and their pieces."""
    pieces = await pieces_of(store)
    if not pieces:
        return []
    found = []
    products = await store.find(
        "products", {"status": "approved"}, sort=[("position", 1)], limit=100
    )
    for one in products:
        few = [(v, n) for v in lines_of(one) if (n := pieces.get((one["_id"], v))) is not None]
        if few := [(v, n) for v, n in few if level_of(n) in ("low", "sold_out")]:
            found.append((one, few))
    return found


async def running_out(store: StoreData) -> tuple[int, int]:
    """How many products are sold out, or almost, in at least one version."""
    pieces = await pieces_of(store)
    if not pieces:
        return 0, 0
    products = await store.find("products", {"status": "approved"}, limit=100)
    levels = [{level_of(pieces.get((p["_id"], v))) for v in lines_of(p)} for p in products]
    out = sum("sold_out" in one for one in levels)
    return out, sum("low" in one and "sold_out" not in one for one in levels)


def _record(line: Record) -> Record:
    return {"product_id": line["product_id"], "variant_id": line["variant_id"]}


def taking(taken: Iterable[Record]) -> list[Change]:
    """Nothing is saved if one of them is no longer there (FR-214)."""
    now = datetime.now(UTC)
    return [
        Change(
            "stock",
            {**_record(one), "quantity": {"$gte": one["quantity"]}},
            {"$inc": {"quantity": -one["quantity"]}, "$set": {"updated_at": now}},
            required=True,
        )
        for one in taken
    ]


def returning(taken: Iterable[Record]) -> list[Change]:
    """What is not counted any more takes nothing back (FR-216)."""
    now = datetime.now(UTC)
    return [
        Change(
            "stock",
            {**_record(one), "quantity": {"$lte": MOST_PIECES - one["quantity"]}},
            {"$inc": {"quantity": one["quantity"]}, "$set": {"updated_at": now}},
        )
        for one in taken
    ]
