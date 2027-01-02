"""Products that begin as a photo (012, FR-1112, FR-1113, FR-1118 to FR-1120).

A photo has no name and no price yet, so it is no product. A draft holds what the owner has said so
far. It has the number of its later product from the beginning, so its photos never have to move.
When every draft is complete, they become products, and wait for today's approval.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from fastapi import APIRouter, Query, Request
from pydantic import Field, model_validator

from store_builder.agents.schemas import Line, Minor, Strict, Text
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.commerce.products import (
    MOST,
    CatalogView,
    Content,
    Option,
    active_products,
    check_not_making,
    currency_by_hand,
    give_slugs,
    new_product,
    view_catalog,
)
from store_builder.core.config import Settings
from store_builder.core.database import (
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Part,
    Record,
    Remove,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.images.storage import DROP, HELD, IMAGES, place
from store_builder.images.storage import MOST as MOST_PICTURES
from store_builder.jobs.queue import FAILURES, enqueue
from store_builder.marketplace.catalog import MAX_OPTIONS, MAX_VARIANTS, combine
from store_builder.own.photos import free_left, known, take, there_already
from store_builder.trust.checking import check_products
from store_builder.usage.limits import Needs
from store_builder.workspaces.access import Workspace, know_what_is_paid

router = APIRouter(prefix="/workspaces/{workspace_id}/photo-drafts", tags=["own things"])
DRAFTS = "photo_drafts"
SUGGEST = "suggest_from_photos"
OTHER = "Products"  # the category, if the owner names none
Word = Literal["name", "description", "category"]


class Edit(Strict):
    """Everything may still be empty."""

    revision: int  # the one on screen, so that a newer change is never written over
    name: Annotated[Line, Field(max_length=120)] = ""
    description: Annotated[Text, Field(max_length=2000)] = ""
    category: Annotated[Line, Field(max_length=60)] = ""
    price_minor: Minor | None = None
    options: list[Option] = Field(default_factory=list, max_length=MAX_OPTIONS)

    @model_validator(mode="after")
    def versions_fit(self) -> "Edit":
        names = [one.name.casefold() for one in self.options]
        if len(set(names)) != len(names):
            raise ValueError("Give each option a different name.")
        total = 1
        for one in self.options:
            if len(set(one.values)) != len(one.values):
                raise ValueError("Each option can list a choice only once.")
            total *= len(one.values)
        if total > MAX_VARIANTS:
            raise ValueError(f"Use at most {MAX_VARIANTS} versions. Remove some choices.")
        return self


class OnePrice(Strict):
    price_minor: Minor


class Join(Strict):
    drafts: list[UUID] = Field(min_length=2, max_length=MOST_PICTURES)  # the first one stays


class Looks(Strict):
    photos: int = Field(ge=1, le=MOST)  # as many as the button said


class Split(Strict):
    photo: UUID


class DraftView(Strict):
    id: UUID
    revision: int
    position: int
    photos: list[UUID]
    name: str
    description: str
    category: str
    price_minor: int | None
    options: list[Option]
    suggested: list[Word]
    looked: Literal["done", "unclear", "failed"] | None  # what came of the AI's look
    missing: list[Literal["name", "price"]]


class DraftsView(Strict):
    drafts: list[DraftView]
    currency: str
    products: int  # that are in the store already
    room: int  # how many more products fit
    over: int  # how many products there are too many, before some photos are put together
    left: int  # how many more pictures fit
    free: bool  # there is no plan yet, so only a few photos fit
    photos_allowed: bool
    photos_to_ai: bool  # the owner has read where photos go, and wants suggestions
    can_suggest: bool  # whether an AI can look at photos at all. Only the owner starts it.
    to_look_at: int  # for how many it could suggest something


def _view(draft: Record) -> DraftView:
    missing: list[Literal["name", "price"]] = []
    if not draft.get("name"):
        missing.append("name")
    if "price_minor" not in draft:
        missing.append("price")
    return DraftView(
        id=draft["_id"],
        revision=draft["revision"],
        position=draft["position"],
        photos=draft["photos"],
        name=draft.get("name", ""),
        description=draft.get("description", ""),
        category=draft.get("category", ""),
        price_minor=draft.get("price_minor"),
        options=draft.get("options", []),
        suggested=draft.get("suggested", []),
        looked=draft.get("looked"),
        missing=missing,
    )


async def all_drafts(store: StoreData) -> list[Record]:
    order = [("position", 1), ("created_at", 1), ("_id", 1)]
    return await store.find(DRAFTS, {}, sort=order, limit=MOST_PICTURES)


def to_look_at(drafts: list[Record]) -> list[Record]:
    """Those without a name that the AI has not looked at. One that failed can be tried again.
    Not more at once than a store can have products."""
    new = (one for one in drafts if not one.get("name") and one.get("looked") in (None, "failed"))
    return list(new)[:MOST]


async def _all(workspace: Workspace, request: Request) -> DraftsView:
    store = workspace.store
    settings: Settings = request.app.state.settings
    about = await store.about()
    drafts, products = await all_drafts(store), await active_products(store)
    brief = await store.find_one("briefs", {}) or {}
    plan = (brief.get("summary") or {}).get("plan") or {}
    held = await store.aggregate(IMAGES, [{"$match": HELD}, {"$project": {"_id": 1}}])
    left, free = max(0, MOST_PICTURES - len(held)), await free_left(store)
    return DraftsView(
        drafts=[_view(one) for one in drafts],
        currency=plan.get("currency") or brief.get("currency") or "USD",
        products=len(products),
        room=max(0, MOST - len(products) - len(drafts)),
        over=max(0, len(products) + len(drafts) - MOST),
        left=left if free is None else min(left, free),
        free=free is not None,
        photos_allowed="photos_allowed" in about,
        photos_to_ai=bool(about.get("photos_to_ai")),
        can_suggest=settings.seeing_model_provider != "off" and workspace.helper is None,
        to_look_at=len(to_look_at(drafts)),
    )


def _changed() -> AppError:
    return AppError(
        409,
        "draft_changed",
        "This was changed on another page a moment ago.",
        "Refresh the page and check it again.",
        work_saved=True,
    )


async def _find(store: StoreData, draft_id: UUID) -> Record:
    draft = await store.find_one(DRAFTS, {"_id": draft_id})
    if draft is None:
        raise not_found()
    return draft


async def _save(store: StoreData, *parts: Part) -> None:
    try:
        await store.save_together(*parts)
    except (ConditionFailed, DuplicateRecord):
        raise _changed() from None


def _new(draft_id: UUID, photo_id: UUID, position: int) -> Record:
    now = datetime.now(UTC)
    return {
        "_id": draft_id,
        "position": position,
        "photos": [photo_id],
        "revision": 1,
        "created_at": now,
        "updated_at": now,
    }


def _touch(draft: Record, update: Record) -> Change:
    """Only if it is still as it was read."""
    fields = {**update.get("$set", {}), "updated_at": datetime.now(UTC)}
    return Change(
        DRAFTS,
        {"_id": draft["_id"], "revision": draft["revision"]},
        {**update, "$set": fields, "$inc": {"revision": 1}},
        required=True,
    )


@router.get("")
async def read(workspace: Workspace, request: Request, user: CurrentUser) -> DraftsView:
    await know_what_is_paid(workspace, request, user)
    return await _all(workspace, request)


@router.post("", status_code=201)
async def add(
    id: UUID,
    at: Annotated[int, Query(ge=1, le=100_000)],
    request: Request,
    workspace: Workspace,
    accounts: Accounts,
    user: CurrentUser,
) -> DraftView:
    """The body is one photo. `at` is its place among all that were chosen, because two are sent
    at the same time, and the later one can arrive first."""
    store = workspace.store
    if before := await known(store, id):
        return _view(await _find(store, before["product_id"]))
    # More photos than products are fine: the owner puts those of one product together afterwards.
    if len(await active_products(store)) >= MOST:
        raise AppError(
            409,
            "too_many_products",
            f"A store can have at most {MOST} products.",
            "Remove one first, or add this photo to a product that you have.",
            work_saved=True,
        )
    photo = await take(request, workspace, accounts, id, user)
    draft = _new(uuid5(NAMESPACE_URL, f"{store.store_id}/{id}/draft"), id, at)
    image = {**photo, **place("product", draft["_id"]), "alt": "Photo of a product"}
    try:
        await store.save_together(Insert(IMAGES, [image]), Insert(DRAFTS, [draft]))
    except DuplicateRecord:
        if before := await known(store, id):
            return _view(await _find(store, before["product_id"]))
        raise there_already() from None
    return _view(draft)


@router.patch("/{draft_id}")
async def edit(draft_id: UUID, body: Edit, workspace: Workspace) -> DraftView:
    store = workspace.store
    draft = await _find(store, draft_id)
    if draft["revision"] != body.revision:
        raise _changed()
    said: Record = body.model_dump(exclude={"revision"})
    # The database wants a field, or nothing at all.
    given = {name: value for name, value in said.items() if value}
    empty = {name: "" for name in said if name not in given and name in draft}
    left = [one for one in draft.get("suggested", []) if draft.get(one) == given.get(one)]
    if left != draft.get("suggested", []):
        given["suggested"] = left
    if not empty and all(draft.get(name) == value for name, value in given.items()):
        return _view(draft)
    await _save(store, _touch(draft, {"$set": given, **({"$unset": empty} if empty else {})}))
    return _view(await _find(store, draft_id))


@router.post("/price")
async def one_price(body: OnePrice, workspace: Workspace, request: Request) -> DraftsView:
    """Only for those without one."""
    change = {
        "$set": {"price_minor": body.price_minor, "updated_at": datetime.now(UTC)},
        "$inc": {"revision": 1},
    }
    await _save(workspace.store, Change(DRAFTS, {"price_minor": {"$exists": False}}, change))
    return await _all(workspace, request)


@router.post("/join")
async def join(body: Join, workspace: Workspace, request: Request) -> DraftsView:
    """Several photos of one product. The words of the first draft stay, and what it does not say
    is taken from the others."""
    store = workspace.store
    if len(set(body.drafts)) != len(body.drafts):
        raise not_found()
    first, *others = [await _find(store, one) for one in body.drafts]
    photos = [photo for one in (first, *others) for photo in one["photos"]]
    words: Record = {"photos": photos}
    suggested = list(first.get("suggested", []))
    for name in ("name", "description", "category", "price_minor", "options"):
        giver = next((one for one in others if one.get(name)), None)
        if not first.get(name) and giver:
            words[name] = giver[name]
            if name in giver.get("suggested", []):
                suggested.append(name)
    if suggested:
        words["suggested"] = suggested
    gone = [one["_id"] for one in others]
    await _save(
        store,
        _touch(first, {"$set": words}),
        # Each one as it was read, so that nothing typed just now is lost.
        *(_touch(one, {}) for one in others),
        Change(
            IMAGES,
            {"kind": "product", "product_id": {"$in": gone}},
            {"$set": {"product_id": first["_id"]}},
        ),
        Remove(DRAFTS, {"_id": {"$in": gone}}),
    )
    return await _all(workspace, request)


@router.post("/suggest", status_code=202)
async def suggest(body: Looks, workspace: Workspace, request: Request, user: CurrentUser) -> None:
    """The AI looks at each photo without a name, once the owner has agreed to where they go."""
    store, settings = workspace.store, request.app.state.settings
    refused = None
    if settings.seeing_model_provider == "off":
        refused = "seeing_off"
    elif not (await store.about()).get("photos_to_ai"):
        refused = "photos_not_shared"
    if refused:
        message, next_action = FAILURES[refused]
        raise AppError(409, refused, message, next_action, work_saved=True)
    if len(to_look_at(await all_drafts(store))) != body.photos:
        raise _changed()
    await enqueue(store, SUGGEST, 1, user.id, needs=Needs(ai=1, photos=body.photos))


@router.post("/{draft_id}/split")
async def split(draft_id: UUID, body: Split, workspace: Workspace, request: Request) -> DraftsView:
    """One photo becomes a product of its own again. The words stay where they are."""
    store = workspace.store
    draft = await _find(store, draft_id)
    if body.photo not in draft["photos"] or len(draft["photos"]) == 1:
        raise not_found()
    left = [one for one in draft["photos"] if one != body.photo]
    fresh = _new(uuid4(), body.photo, draft["position"])
    await _save(
        store,
        _touch(draft, {"$set": {"photos": left}}),
        Insert(DRAFTS, [fresh]),
        Change(IMAGES, {"_id": body.photo}, {"$set": {"product_id": fresh["_id"]}}, required=True),
    )
    return await _all(workspace, request)


@router.delete("/{draft_id}")
async def remove(draft_id: UUID, workspace: Workspace, request: Request) -> DraftsView:
    """With its photos. No version of the store can show them yet."""
    store = workspace.store
    draft = await _find(store, draft_id)
    await _save(
        store,
        _touch(draft, {}),
        Change(IMAGES, {"_id": {"$in": draft["photos"]}, **HELD}, DROP),
        Remove(DRAFTS, {"_id": draft_id}),
    )
    return await _all(workspace, request)


@router.post("/finish")
async def finish(workspace: Workspace) -> CatalogView:
    """All drafts become products that wait for the owner's approval, as every new product does."""
    store = workspace.store
    await check_not_making(store)
    drafts = await all_drafts(store)
    if not drafts:
        return await view_catalog(store, workspace.helper)  # an earlier click did it
    if unready := [one for one in drafts if _view(one).missing]:
        count = len(unready)
        raise AppError(
            409,
            "drafts_incomplete",
            f"{count} {'product still needs' if count == 1 else 'products still need'} a name "
            "or a price.",
            "Fill them in, or remove those that you do not sell.",
            work_saved=True,
        )
    products = await active_products(store)
    if (count := len(products) + len(drafts)) > MOST:
        raise AppError(
            409,
            "too_many_products",
            f"These are {count} products, and a store can have at most {MOST}.",
            "Put photos of the same product together, or remove some.",
            work_saved=True,
        )
    currency = await currency_by_hand(store)
    brief = await store.find_one("briefs", {}) or {}
    position = max((one["position"] for one in products), default=0)
    parts: list[Part] = []
    records = []
    for number, draft in enumerate(drafts, start=1):
        content = _content(draft, brief.get("category") or OTHER)
        first, *more = draft["photos"]
        shown = {"kind": "image", "ref": str(first), "alt": content.name}
        others = [{"ref": str(one), "alt": content.name} for one in more]
        record = new_product(draft["_id"], content, currency, position + number)
        records.append({**record, "image": shown, **({"pictures": others} if others else {})})
        parts += [
            _touch(draft, {}),  # nothing typed on another page is lost
            Change(IMAGES, {"_id": {"$in": draft["photos"]}}, {"$set": {"alt": content.name}}),
            Change(IMAGES, {"_id": first, **HELD}, {"$set": {"current": True}}, required=True),
        ]
    await give_slugs(store, records)
    gone = Remove(DRAFTS, {"_id": {"$in": [one["_id"] for one in drafts]}})
    await _save(store, *parts, Insert("products", records), gone)
    await check_products(store)
    return await view_catalog(store, workspace.helper)


def _content(draft: Record, category: str) -> Content:
    """A product needs a text and a category. Nothing is made up for them."""
    options, choices = combine(draft.get("options", []))
    price = draft["price_minor"]
    return Content.model_validate(
        {
            "name": draft["name"],
            "description": draft.get("description") or draft["name"],
            "category": draft.get("category") or category,
            "price_minor": price,
            "options": options,
            "variants": [{"choices": one, "price_minor": price} for one in choices]
            if options
            else [],
        }
    )
