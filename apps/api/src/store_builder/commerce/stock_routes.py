"""The owner's numbers of pieces (FR-213)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.stock import (
    MOST_PIECES,
    MOST_RECORDS,
    Level,
    level_of,
    lines_of,
    pieces_of,
)
from store_builder.commerce.storefront_routes import approved_products
from store_builder.core.database import DuplicateRecord, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event, record_event
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.names import ChangedBy, changed_by, names_of

router = APIRouter(prefix="/workspaces/{workspace_id}/stock", tags=["stock"])


class StockLine(Strict):
    variant_id: UUID | None
    label: str  # such as "Small". Empty for a product without versions.
    quantity: int | None  # nothing: not counted
    level: Level
    changed: ChangedBy | None = None  # who did it last, in a store with helpers


class StockProduct(Strict):
    product_id: UUID
    name: str
    lines: list[StockLine]


class StockList(Strict):
    products: list[StockProduct]


class NewNumber(Strict):
    product_id: UUID
    variant_id: UUID | None = None
    quantity: int | None = Field(None, ge=0, le=MOST_PIECES)  # nothing: stop counting
    seen: int | None = Field(None, ge=0, le=MOST_PIECES)  # the number that the owner saw


async def _view(store: StoreData) -> StockList:
    pieces, names = await pieces_of(store), await names_of(store)
    records = await store.find("stock", {"changed": {"$exists": True}}, limit=MOST_RECORDS)
    who = {(one["product_id"], one["variant_id"]): changed_by(one, names) for one in records}

    def line(product: Record, variant_id: UUID | None, label: str) -> StockLine:
        left = pieces.get((product["_id"], variant_id))
        return StockLine(
            variant_id=variant_id,
            label=label,
            quantity=left,
            level=level_of(left),
            changed=who.get((product["_id"], variant_id)),
        )

    return StockList(
        products=[
            StockProduct(
                product_id=product["_id"],
                name=product["name"],
                lines=[
                    line(product, one["id"], ", ".join(one["choices"].values()))
                    for one in product.get("variants", [])
                ]
                or [line(product, None, "")],
            )
            for product in await approved_products(store)
        ]
    )


@router.get("")
async def read(workspace: Workspace) -> StockList:
    return await _view(workspace.store)


async def _forget_what_is_gone(store: StoreData) -> None:
    """Numbers of removed products, and of versions that they no longer have."""
    counted = (await pieces_of(store)).keys()
    query = {"_id": {"$in": [one for one, _ in counted]}, "status": {"$ne": "archived"}}
    products = await store.find("products", query, limit=MOST_RECORDS)
    there = {(one["_id"], variant) for one in products for variant in lines_of(one)}
    for product_id, variant_id in counted - there:
        await store.delete("stock", {"product_id": product_id, "variant_id": variant_id})


@router.put("")
async def write(body: NewNumber, workspace: Workspace, user: CurrentUser) -> StockList:
    """An order may have changed the number since. Then the owner has to look again."""
    store = workspace.store
    product = await store.find_one("products", {"_id": body.product_id, "status": "approved"})
    if product is None or body.variant_id not in lines_of(product):
        raise not_found()
    which = {"product_id": body.product_id, "variant_id": body.variant_id}
    now = datetime.now(UTC)
    changed = {"user_id": user.id, "at": now}
    event = new_event(
        "stock.changed",
        user_id=user.id,
        product_id=str(body.product_id),
        before=body.seen,
        after=body.quantity,
    )
    same = {**which, "quantity": body.seen}
    if body.seen is None:
        saved = await store.find_one("stock", which) is None
        if saved and body.quantity is not None:
            try:
                new = {
                    "_id": uuid4(), **which, "quantity": body.quantity, "updated_at": now,
                    "changed": changed,
                }  # fmt: skip
                await store.insert("stock", new, event=event)
            except DuplicateRecord:
                saved = False
    elif body.quantity is None:
        saved = await store.delete("stock", same) == 1
        if saved:
            await record_event(store, event)
    else:
        fields = {"$set": {"quantity": body.quantity, "updated_at": now, "changed": changed}}
        saved = await store.update_one("stock", same, fields, event=event) is not None
    if not saved:
        raise AppError(
            409,
            "stock_changed",
            "This number changed in the meantime, for example because of an order.",
            "Look at the new number, then change it again.",
            work_saved=True,
        )
    await _forget_what_is_gone(store)
    return await _view(store)
