"""The owner's numbers for shipping, customs, and their margin, and what changed at suppliers
(011, FR-1008, FR-1009, FR-1015, FR-1018, FR-1025).

Nothing here is in the list of what helpers may do, so all of it is only for the owner.
"""

from datetime import UTC, datetime
from typing import Annotated, Self
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import Field, model_validator

from store_builder.agents.schemas import Strict
from store_builder.commerce.products import (
    A_DAY,
    CatalogView,
    OwnCosts,
    find_product_of,
    view_catalog,
)
from store_builder.core.config import Settings
from store_builder.core.database import (
    AnswerData,
    Change,
    ConditionFailed,
    DuplicateRecord,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.marketplace.catalog import RATES
from store_builder.sourcing.looking import seen
from store_builder.sourcing.rates import rates_now
from store_builder.usage.limits import no_plan
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["sourcing"])


def check_pair(minor: int | None, currency: str | None) -> None:
    if (minor is None) != (currency is None):
        raise ValueError("Give a sum together with its currency.")
    if currency is not None and currency not in RATES:
        raise ValueError("We have no exchange rate for this currency.")


class StoreNumbers(Strict):
    """Nothing means "not known". Zero means that it is free."""

    margin: Annotated[int, Field(ge=1, le=90)] | None = None
    kilo_minor: Annotated[int, Field(ge=0, le=100_000_000)] | None = None
    kilo_currency: str | None = None
    customs: Annotated[int, Field(ge=0, le=200)] | None = None
    revision: int = Field(0, ge=0)  # the one on screen, or 0 if there is none yet

    @model_validator(mode="after")
    def together(self) -> Self:
        check_pair(self.kilo_minor, self.kilo_currency)
        return self


class ProductNumbers(OwnCosts):
    @model_validator(mode="after")
    def together(self) -> Self:
        check_pair(self.own_minor, self.own_currency)
        check_pair(self.shipping_minor, self.shipping_currency)
        return self


class SourcingView(StoreNumbers):
    currencies: list[str]
    rates_day: str


async def _view(store: StoreData) -> SourcingView:
    said = await store.find_one("sourcing", {}) or {}
    return SourcingView(
        **{name: said[name] for name in StoreNumbers.model_fields if name in said},
        currencies=list(RATES),
        rates_day=(await rates_now(store.rates)).day,
    )


def _exactly(body: Strict, **more: object) -> Record:
    """An update after which exactly these fields are there. What is not known is no field."""
    fields = body.model_dump(exclude={"revision"})
    gone = {name: "" for name, value in fields.items() if value is None}
    known = {name: value for name, value in fields.items() if value is not None}
    return {"$set": {**known, **more}, **({"$unset": gone} if gone else {})}


@router.get("/sourcing")
async def read(workspace: Workspace) -> SourcingView:
    return await _view(workspace.store)


@router.put("/sourcing")
async def write(body: StoreNumbers, workspace: Workspace) -> SourcingView:
    """All products follow, except where they have numbers of their own."""
    store, more = workspace.store, {"revision": body.revision + 1, "updated_at": datetime.now(UTC)}
    try:
        if body.revision == 0:
            known = body.model_dump(exclude_none=True)
            await store.insert("sourcing", {"_id": uuid4(), **known, **more})
            return await _view(store)
        if await store.update_one("sourcing", {"revision": body.revision}, _exactly(body, **more)):
            return await _view(store)
    except DuplicateRecord:
        pass  # another window was the first one
    raise AppError(
        409, "changed_elsewhere", "This changed in another window.", "Load the page again.",
        work_saved=True,
    )  # fmt: skip


@router.put("/products/{product_id}/costs")
async def write_costs(product_id: str, body: ProductNumbers, workspace: Workspace) -> CatalogView:
    """Changes no price. With nothing in it, the product is as the whole store again."""
    store = workspace.store
    product = await find_product_of(store, product_id)
    same = {"product_id": product["_id"]}
    known = body.model_dump(exclude_none=True)
    now = datetime.now(UTC)
    if not known:
        await store.delete("product_costs", same)
    elif await store.update_one("product_costs", same, _exactly(body, updated_at=now)) is None:
        try:
            await store.insert(
                "product_costs", {"_id": uuid4(), **same, **known, "updated_at": now}
            )
        except DuplicateRecord:  # another window was faster by a moment
            await store.update_one("product_costs", same, _exactly(body, updated_at=now))
    return await view_catalog(store, workspace.helper)


def _refused(code: str, message: str, next_action: str) -> AppError:
    return AppError(409, code, message, next_action, work_saved=True)


@router.post("/products/{product_id}/look", status_code=202)
async def look_now(product_id: str, workspace: Workspace, request: Request) -> CatalogView:
    """Asks the worker, because only it reaches the marketplace. The page then waits for it."""
    settings: Settings = request.app.state.settings
    store, now = workspace.store, datetime.now(UTC)
    product = await find_product_of(store, product_id)
    same = {"product_id": product["_id"], "provider": settings.marketplace_provider}
    if await store.find_one("product_sources", same) is None:
        raise _refused(
            "no_supplier", "This product has no supplier here.", "You can say what it costs you."
        )
    if store.allowance is not None and store.allowance.needs_plan:
        raise no_plan()
    if not await AnswerData(request.app.state.mongo[settings.mongodb_database]).may_look(now):
        raise _refused(
            "looks_used_up",
            "Suppliers' prices cannot be looked at any more in this month.",
            "Open the supplier's page yourself, or try again next month.",
        )
    free = {**same, "$or": [{"asked_at": {"$exists": False}}, {"asked_at": {"$lte": now - A_DAY}}]}
    asked = {"$set": {"asking": True, "asked_at": now}}
    if await store.update_one("product_sources", free, asked) is None:
        raise _refused(
            "looked_today", "You have looked at this price today already.", "Try again tomorrow."
        )
    return await view_catalog(store, workspace.helper)


@router.post("/sourcing/changes/{change_id}/seen")
async def mark_seen(change_id: UUID, workspace: Workspace) -> CatalogView:
    """The supplier's new price counts from now on. The selling price stays as it is."""
    store, now = workspace.store, datetime.now(UTC)
    change = await store.find_one("source_changes", {"_id": change_id})
    if change is None:
        raise not_found()
    source = await store.find_one("product_sources", {"product_id": change["product_id"]})
    done = {"$set": {"seen_at": now}, "$unset": {"open": ""}}
    parts = [Change("source_changes", {"_id": change_id, "open": True}, done, required=True)]
    if source and (update := seen(change, source, now)):
        same = {"_id": source["_id"], "now_minor": source.get("now_minor")}
        parts.append(Change("product_sources", same, update, required=True))
    try:
        await store.save_together(*parts)
    except ConditionFailed:
        # Seen already in another window, or looked at in this moment. The page shows which.
        pass
    return await view_catalog(store, workspace.helper)
