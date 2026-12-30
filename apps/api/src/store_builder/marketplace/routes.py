"""Searching for products with words or a photo (FR-044, FR-045)."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Self
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, Response
from pydantic import Field, model_validator

from store_builder.agents.schemas import Line, Minor, Name, Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.products import (
    ACTIVE,
    check_not_making,
    check_room,
    confirmed_plan,
)
from store_builder.core.config import Settings
from store_builder.core.database import PhotoLinkData, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.jobs.queue import FAILURES, enqueue
from store_builder.marketplace.base import MARKETPLACES, Facts, Marketplace
from store_builder.marketplace.catalog import convert
from store_builder.marketplace.fake import NAME as FAKE
from store_builder.marketplace.jobs import ADD_PRODUCT, SEARCH_PRODUCTS
from store_builder.marketplace.photos import (
    MOST_BYTES,
    UnsuitablePhoto,
    clean_photo,
    hash_token,
)
from store_builder.sourcing.costs import cost_of, suggested
from store_builder.sourcing.losses import numbers_of
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/product-searches", tags=["product search"])
photo_router = APIRouter(prefix="/search-photos", tags=["product search"])
KEEP_PHOTO = timedelta(hours=24)
Quantity = Annotated[int, Field(ge=1, le=100_000)]


class Filters(Strict):
    marketplaces: list[Marketplace] = Field(default=list(MARKETPLACES), min_length=1, max_length=2)
    highest_price_minor: Minor | None = None  # the supplier's price, in the store's currency
    max_quantity: Quantity | None = None
    only_verified: bool = False
    only_ready: bool = False

    @model_validator(mode="after")
    def somebody_can_say_it(self) -> Self:
        if (self.only_verified or self.only_ready) and "alibaba" not in self.marketplaces:
            raise ValueError("1688 does not say this about its products. Choose Alibaba too.")
        return self


class Search(Filters):
    words: Annotated[Line, Field(min_length=2, max_length=100)]


class Choice(Strict):
    marketplace: Marketplace
    listing_id: str = Field(max_length=64)
    category: Name


class ResultView(Strict):
    marketplace: Marketplace
    listing_id: str
    title: str
    cost_minor: int
    cost_currency: str
    cost_in_store_currency: int | None
    suggested_price_minor: int | None
    min_quantity: int | None
    supplier_name: str | None
    facts: Facts
    url: str | None
    photo_url: str | None
    added: bool


class SearchView(Strict):
    id: UUID
    status: Literal["queued", "running", "waiting_for_approval", "succeeded", "failed", "cancelled"]
    words: str
    by_photo: bool
    is_example: bool
    currency: str
    rates_day: str  # of the exchange rates
    not_searched: list[Marketplace]  # because it does not say what was asked for
    results: list[ResultView]


class SearchPage(Strict):
    photo_search: bool  # whether a photo can be used at all
    latest: SearchView | None


async def _view(store: StoreData, job: Record) -> SearchView:
    kept = await store.find(
        "product_candidates",
        {"job_id": job["_id"]},
        sort=[("details.position", 1), ("_id", 1)],
        limit=60,
    )
    active = [p["_id"] for p in await store.find("products", ACTIVE, limit=300)]
    sources = await store.find("product_sources", {"product_id": {"$in": active}}, limit=300)
    added = {(s["marketplace"], s["listing_id"]) for s in sources}
    wanted = job["input"]
    currency, numbers = wanted["currency"], await numbers_of(store)
    results = []
    for record in kept:
        item = record["details"]["candidate"]
        cost = item["price_minor"], item["currency"]
        results.append(
            ResultView(
                **{key: item[key] for key in ("marketplace", "listing_id", "title", "url")},
                **{key: item[key] for key in ("min_quantity", "supplier_name", "photo_url")},
                facts=Facts.model_validate(item.get("facts") or {}),
                cost_minor=item["price_minor"],
                cost_currency=item["currency"],
                cost_in_store_currency=convert(*cost, currency, numbers.rates),
                suggested_price_minor=suggested(
                    numbers, currency, cost, cost_of(numbers, currency, cost)
                ),
                added=(item["marketplace"], item["listing_id"]) in added,
            )
        )
    return SearchView(
        id=job["_id"],
        status=job["status"],
        words=wanted.get("words", ""),
        by_photo=wanted.get("by_photo", False),
        is_example=any(r["details"]["provider"] == FAKE for r in kept),
        currency=currency,
        rates_day=numbers.rates.day,
        not_searched=(
            [one for one in wanted["marketplaces"] if one != "alibaba"]
            if wanted.get("only_verified") or wanted.get("only_ready")
            else []
        ),
        results=results,
    )


async def _find(store: StoreData, job_id: str) -> Record:
    try:
        job = await store.find_one("jobs", {"_id": UUID(job_id), "kind": "search_products"})
    except ValueError:
        job = None
    if job is None:
        raise not_found()
    return job


@router.get("")
async def latest(workspace: Workspace, request: Request) -> SearchPage:
    settings: Settings = request.app.state.settings
    jobs = await workspace.store.find(
        "jobs", {"kind": "search_products"}, sort=[("created_at", -1), ("_id", 1)], limit=1
    )
    view = await _view(workspace.store, jobs[0]) if jobs else None
    return SearchPage(photo_search=settings.photo_search, latest=view)


@router.get("/{job_id}")
async def read(job_id: str, workspace: Workspace) -> SearchView:
    return await _view(workspace.store, await _find(workspace.store, job_id))


def _details(filters: Filters, currency: str, **more: object) -> Record:
    return {**filters.model_dump(), **more, "currency": currency}


@router.post("", status_code=202)
async def search(body: Search, workspace: Workspace, user: CurrentUser) -> SearchView:
    plan = await confirmed_plan(workspace.store)
    job = await enqueue(
        workspace.store,
        "search_products",
        SEARCH_PRODUCTS.version,
        user.id,
        details=_details(body, plan["currency"]),
    )
    return await _view(workspace.store, job)


@router.post("/photo", status_code=202)
async def search_with_photo(
    request: Request,
    workspace: Workspace,
    user: CurrentUser,
    filters: Annotated[Filters, Query()],
) -> SearchView:
    """The request's body is the photo itself."""
    settings: Settings = request.app.state.settings
    store = workspace.store
    if not settings.photo_search:
        message, next_action = FAILURES["photo_search_off"]
        raise AppError(409, "photo_search_off", message, next_action, work_saved=True)
    plan = await confirmed_plan(store)
    try:
        photo = await asyncio.to_thread(clean_photo, await _read_body(request))
    except UnsuitablePhoto as problem:
        raise AppError(
            422,
            "photo_unsuitable",
            str(problem),
            "Choose another photo. Nothing was sent.",
            work_saved=True,
            fields={"photo": str(problem)},
        ) from None
    job_id, photo_id, now = uuid4(), uuid4(), datetime.now(UTC)
    record = {
        "_id": photo_id,
        "job_id": job_id,
        "data": photo,
        "expires_at": now + KEEP_PHOTO,
        "created_at": now,
    }
    # Saved first, so that a worker never starts without it.
    await store.insert("search_photos", record)
    try:
        job = await enqueue(
            store,
            "search_products",
            SEARCH_PRODUCTS.version,
            user.id,
            details=_details(filters, plan["currency"], by_photo=True),
            job_id=job_id,
        )
    except AppError:
        await store.delete("search_photos", {"_id": photo_id})
        raise
    return await _view(store, job)


async def _read_body(request: Request) -> bytes:
    """Stops reading as soon as the photo is too large."""
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MOST_BYTES:
            break
    return bytes(data)


@router.post("/{job_id}/add", status_code=202)
async def add(job_id: str, body: Choice, workspace: Workspace, user: CurrentUser) -> None:
    """Prepares one result as a new draft product, in the background."""
    store = workspace.store
    await check_not_making(store)
    await confirmed_plan(store)
    await check_room(store)
    job = await _find(store, job_id)
    chosen = {
        "job_id": job["_id"],
        "marketplace": body.marketplace,
        "listing_id": body.listing_id,
    }
    record = await store.find_one("product_candidates", chosen)
    if record is None:
        raise not_found()
    details = {"candidate": record["details"]["candidate"], "category": body.category}
    await enqueue(store, "add_product", ADD_PRODUCT.version, user.id, details=details)


@photo_router.get("/{token}")
async def linked_photo(token: str, request: Request) -> Response:
    """For the search service, which fetches the photo itself. The link stops after 15 minutes."""
    settings: Settings = request.app.state.settings
    photos = PhotoLinkData(request.app.state.mongo[settings.mongodb_database])
    data = await photos.find(hash_token(token), datetime.now(UTC))
    if data is None:
        raise not_found()
    return Response(data, media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})
