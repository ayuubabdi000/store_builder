"""Reading, editing, and approving a store's products (FR-017 to FR-019, FR-047).

A draft is private until its owner approves the catalog. Edits to an approved product apply at
once. The source of a found product is shown to its owner only.
"""

import hashlib
import re
import unicodedata
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from fastapi import APIRouter
from pydantic import Field, model_validator

from store_builder.agents.schemas import Line, Minor, Name, NameValue, Strict, Text
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.lowering import asked, lowest, own_prices, pushed
from store_builder.core.database import (
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.images.storage import placeholder, supplier_photo_withdrawn
from store_builder.jobs.queue import FAILURES, job_running, unfinished_job
from store_builder.marketplace.base import Facts
from store_builder.marketplace.catalog import (
    MAX_OPTIONS,
    MAX_VARIANTS,
    SIZE,
    combine,
    has_size,
    read_sizes,
)
from store_builder.sourcing.costs import Numbers, first_order, suggested, worst
from store_builder.sourcing.losses import ask_before_loss, by_product, numbers_of, price_changed
from store_builder.trust.checking import check_products
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.names import ChangedBy, Names, changed_by, names_of

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["products"])
MAKES_PRODUCTS = ("create_store", "create_products", "create_samples", "add_product")
MOST = 100
A_DAY = timedelta(hours=24)
ACTIVE: Record = {"status": {"$ne": "archived"}}
ARCHIVE: Record = {"$set": {"status": "archived"}}
Availability = Literal["available", "unavailable"]


# What an owner sends


class Option(Strict):
    name: Name
    values: list[Name] = Field(min_length=1, max_length=50)


class Variant(Strict):
    choices: dict[str, str]
    price_minor: Minor
    availability: Availability = "available"


class Content(Strict):
    """Everything an owner may edit."""

    name: Annotated[Line, Field(min_length=1, max_length=120)]
    description: Annotated[Text, Field(min_length=1, max_length=2000)]
    category: Name
    price_minor: Minor
    availability: Availability = "available"
    tax_free: bool = False
    attributes: list[NameValue] = Field(default_factory=list, max_length=20)
    options: list[Option] = Field(default_factory=list, max_length=MAX_OPTIONS)
    variants: list[Variant] = Field(default_factory=list, max_length=MAX_VARIANTS)

    @model_validator(mode="after")
    def options_and_variants_agree(self) -> "Content":
        names = [option.name.casefold() for option in self.options]
        if len(set(names)) != len(names):
            raise ValueError("Give each option a different name.")
        if any(len(set(option.values)) != len(option.values) for option in self.options):
            raise ValueError("Each option can list a choice only once.")
        if bool(self.options) != bool(self.variants):
            raise ValueError("A product with options needs at least one version.")
        allowed = {option.name: option.values for option in self.options}
        seen: list[dict[str, str]] = []
        for variant in self.variants:
            fits = variant.choices.keys() == allowed.keys() and all(
                value in allowed[name] for name, value in variant.choices.items()
            )
            if not fits or variant.choices in seen:
                raise ValueError("Each version needs its own mix of the listed choices.")
            seen.append(variant.choices)
        return self


class Edit(Content):
    revision: int  # the one on screen, so that a newer change is never overwritten
    no_sizes: bool = False  # the owner says that no size is needed
    loss_agreed: int | None = None  # the sum of all losses that they have read


class Sizes(Strict):
    category: Name
    answer: Annotated[Line, Field(max_length=300)] = ""
    no_sizes: bool = False


class PhotoRights(Strict):
    confirmed: bool


class Approval(Strict):
    version: str = Field(max_length=64)  # what was on screen
    loss_agreed: int | None = None


# What an owner sees


class VariantView(Variant):
    id: UUID


class PhotoView(Strict):
    """What helpers need for pictures. Who sells it, and for how much, is only for the owner."""

    photo_url: str | None
    photo_rights_confirmed: bool


class SourceView(PhotoView):
    """Private. No public route may return it, and no helper gets it."""

    marketplace: str
    listing_id: str
    url: str | None
    supplier_name: str | None
    cost_minor: int
    cost_currency: str
    min_quantity: int | None
    facts: Facts
    reason: str | None  # why it was chosen, if the owner did not choose it


class OwnCosts(Strict):
    """What the owner says about one product. It comes before everything else (011, FR-1008)."""

    own_minor: Annotated[int, Field(ge=0, le=100_000_000)] | None = None
    own_currency: str | None = None
    shipping_minor: Annotated[int, Field(ge=0, le=100_000_000)] | None = None  # for one piece
    shipping_currency: str | None = None
    customs: Annotated[int, Field(ge=0, le=200)] | None = None
    other_minor: Annotated[int, Field(ge=0, le=100_000_000)] | None = None
    weight_grams: Annotated[int, Field(ge=1, le=1_000_000)] | None = None


class SourceChange(Strict):
    """Something at the supplier that the owner has not seen yet (011, FR-1015)."""

    id: UUID
    what: Literal["dearer", "loss", "gone", "changed"]
    because: Literal["supplier", "money"] | None = None
    before_minor: int | None = None
    after_minor: int | None = None
    currency: str | None = None
    at: datetime


class CostView(Strict):
    """Of one piece of the version that earns least. None means "not known", and never zero."""

    piece: int | None
    shipping: int | None
    customs: int | None
    other: int
    known: int  # all known parts together
    complete: bool
    price: int  # what a shopper pays now
    price_without_tax: int
    earned: int | None  # only if everything is known. Below zero, it is lost.
    at_least_lost: int | None  # if the known parts alone are more than the price
    first_order: int | None  # what the supplier wants for the smallest order
    suggested: int | None
    weight_grams: int | None
    weight_from: Literal["marketplace", "owner"] | None
    rate: str | None
    rate_day: str | None
    given: OwnCosts
    changes: list[SourceChange]
    looked_at: datetime | None  # the last clear answer of the marketplace
    gone_since: datetime | None  # the marketplace did not find it any more
    looking: bool  # the owner waits for one now
    can_look: bool  # it has a supplier, and nobody has asked today


class Lowered(Strict):
    kind: Literal["percent", "sum"]
    value: int
    begins: datetime
    ends: datetime


class ProductView(Strict):
    id: UUID
    revision: int
    name: str
    description: str
    category: str
    price_minor: int
    currency: str
    availability: Availability
    tax_free: bool
    attributes: list[NameValue]
    options: list[Option]
    variants: list[VariantView]
    approved: bool
    source: Literal["generated", "found", "manual"]
    is_example: bool
    lowered: Lowered | None  # also one that has not begun, or is over
    now_minor: int  # what it costs at this moment
    usual_minor: int | None  # the honest price beside a lowered one
    changed: ChangedBy | None  # who did it last, in a store with helpers
    held: bool  # kept from shoppers, because it is against the rules
    needs_size: bool
    notes: list[str]
    image_id: UUID | None  # a picture that the owner kept
    number: str | None  # the owner's own, from a table
    private: SourceView | PhotoView | None
    costs: CostView | None  # only for the owner


class CategoryView(Strict):
    name: str
    planned: int
    found: int


class SizeQuestion(Strict):
    category: str
    products: list[str]


class CatalogView(Strict):
    version: str
    currency: str
    plan_confirmed: bool
    approved: bool  # everything shown is approved
    waiting: int  # new products that are not approved yet
    retiring: int  # approved products that the next approval replaces
    categories: list[CategoryView]
    questions: list[SizeQuestion]
    blocked_by: list[str]  # why the catalog cannot be approved yet
    products: list[ProductView]


# Records


async def active_products(store: StoreData) -> list[Record]:
    order = [("position", 1), ("created_at", 1), ("_id", 1)]
    return await store.find("products", ACTIVE, sort=order, limit=MOST * 3)


def slug_of(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:100].strip("-") or "product"


async def give_slugs(store: StoreData, records: Sequence[Record]) -> None:
    """An address from the name, with a part of the ID when the plain one is taken."""
    used = {r["slug"] for r in await store.find("products", {}, limit=10_000)}
    for record in records:
        slug = slug_of(record["name"])
        if slug in used:
            slug = f"{slug}-{str(record['_id'])[:8]}"
        used.add(slug)
        record["slug"] = slug


def new_product(
    product_id: UUID, content: Content, currency: str, position: int, **more: Any
) -> Record:
    """A draft. Its slug is added by give_slugs."""
    now = datetime.now(UTC)
    return {
        "_id": product_id,
        **fields_of(content),
        "currency": currency,
        "status": "draft",
        "source": "manual",
        "position": position,
        "revision": 1,
        "suggested": False,
        "replaces": False,
        "is_example": False,
        "needs": [],
        "notes": [],
        "created_at": now,
        "updated_at": now,
        **more,
    }


def fields_of(content: Content, old: Record | None = None) -> Record:
    """A version keeps its ID while its choices stay the same, so that carts keep working."""
    ids = [(v["choices"], v["id"]) for v in (old or {}).get("variants", [])]
    picture = (old or {}).get("image", {})
    if picture.get("kind") != "image":  # one that the owner kept stays
        picture = placeholder(content.model_dump())
    variants = [
        {
            "id": next((i for choices, i in ids if choices == v.choices), None) or uuid4(),
            **v.model_dump(),
        }
        for v in content.variants
    ]
    return {
        **content.model_dump(include=set(Content.model_fields) - {"variants"}),
        "variants": variants,
        "image": {**picture, "alt": content.name},
    }


async def confirmed_plan(store: StoreData) -> Record:
    brief = await store.find_one("briefs", {})
    if not brief or not brief.get("summary") or not brief.get("summary_confirmed_at"):
        message, next_action = FAILURES["plan_not_confirmed"]
        raise AppError(409, "plan_not_confirmed", message, next_action, work_saved=True)
    plan: Record = brief["summary"]["plan"]
    return plan


async def currency_of(store: StoreData) -> str:
    """From the confirmed plan, or from the brief of somebody who sells already (012)."""
    if (await store.about()).get("way") == "own":
        brief = await store.find_one("briefs", {}) or {}
        if not brief.get("summary_confirmed_at"):
            return str(brief.get("currency") or "USD")
    return str((await confirmed_plan(store))["currency"])


async def currency_by_hand(store: StoreData) -> str:
    """The currency for products that the owner writes. Once credits are on, that needs no business
    plan, because only the AI can make one, and somebody without a paid plan has none (008, US2)."""
    if store.allowance is not None and store.allowance.prices is not None:
        brief = await store.find_one("briefs", {}) or {}
        if not brief.get("summary_confirmed_at"):
            return str(brief.get("currency") or "USD")
    return await currency_of(store)


async def check_not_making(store: StoreData) -> None:
    job = await unfinished_job(store)
    if job and job["kind"] in MAKES_PRODUCTS:
        raise job_running(job)


async def check_room(store: StoreData) -> int:
    """Returns the position for one more product."""
    products = await active_products(store)
    if len(products) >= MOST:
        raise AppError(
            409,
            "too_many_products",
            f"A store can have at most {MOST} products.",
            "Remove one first.",
            work_saved=True,
        )
    return max((p["position"] for p in products), default=0) + 1


# Views


def catalog_version(products: Sequence[Record]) -> str:
    parts = sorted(f"{p['_id']}:{p.get('revision', 1)}:{p['status']}" for p in products)
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _facts_of(source: Record) -> Facts:
    """All unknown for products from before."""
    kept = source.get("facts") or {}
    return Facts.model_validate({name: kept.get(name) for name in Facts.model_fields})


def may_ask(source: Record, now: datetime) -> bool:
    """Whether the owner may have this supplier's price looked at again: once a day (FR-1018)."""
    last = source.get("asked_at")
    return last is None or last <= now - A_DAY


def _source_view(source: Record, helper: Record | None) -> SourceView | PhotoView:
    kind = PhotoView if helper else SourceView
    names = set(kind.model_fields) - {"photo_rights_confirmed"}
    confirmed = source.get("photo_rights_confirmed_at") is not None
    now = source.get("now_minor", source["cost_minor"])
    return kind.model_validate(
        {
            **{name: source.get(name) for name in names},
            "photo_rights_confirmed": confirmed,
            **({} if helper else {"facts": _facts_of(source), "cost_minor": now}),
        }
    )


def _cost_view(
    product: Record,
    source: Record | None,
    own: Record | None,
    numbers: Numbers,
    changes: Sequence[Record],
) -> CostView:
    now = {key: one.now for key, one in asked(product).items()}
    left, currency = worst(product, source, own, numbers, now), product["currency"]
    costs, given = left.costs, own or {}
    count = (source or {}).get("min_quantity")
    same = ("piece", "shipping", "customs", "other", "known", "complete", "weight_grams")
    return CostView(
        **{name: getattr(costs, name) for name in same},
        weight_from=costs.weight_from,
        rate=costs.rate,
        rate_day=costs.rate_day,
        price=left.price,
        price_without_tax=left.net,
        earned=left.left if costs.complete else None,
        at_least_lost=-left.left if left.left < 0 and not costs.complete else None,
        first_order=first_order(numbers, currency, left.amount, count) if count else None,
        suggested=(
            suggested(
                numbers, currency, left.amount, costs, tax_free=product.get("tax_free", False)
            )
            if left.amount
            else None
        ),
        given=OwnCosts(**{name: given[name] for name in OwnCosts.model_fields if name in given}),
        changes=[
            SourceChange(
                id=one["_id"],
                **{k: one[k] for k in SourceChange.model_fields if k in one},
            )
            for one in changes
        ],
        looked_at=(source or {}).get("looked_at"),
        gone_since=(source or {}).get("gone_since"),
        looking=(source or {}).get("asking", False),
        can_look=source is not None and may_ask(source, datetime.now(UTC)),
    )


def _product_view(
    product: Record,
    source: Record | None,
    names: Names,
    helper: Record | None,
    costs: CostView | None,
) -> ProductView:
    price = asked(product)[None]
    same = ("name", "description", "category", "price_minor", "currency", "availability", "source")
    return ProductView(
        **{key: product[key] for key in same},
        **{key: product.get(key, []) for key in ("attributes", "options", "variants", "notes")},
        id=product["_id"],
        revision=product.get("revision", 1),
        approved=product["status"] == "approved",
        is_example=product.get("is_example", False),
        held="held" in product,
        changed=changed_by(product, names),
        tax_free=product.get("tax_free", False),
        lowered=Lowered(**product["lowered"]) if "lowered" in product else None,
        now_minor=price.now,
        usual_minor=price.usual,
        needs_size="size" in product.get("needs", []),
        image_id=product["image"]["ref"] if product["image"].get("kind") == "image" else None,
        number=product.get("item_number"),
        private=_source_view(source, helper) if source else None,
        costs=costs,
    )


async def view_catalog(store: StoreData, helper: Record | None) -> CatalogView:
    """`helper` is the person who asks, if they are not the owner. It has to be said each time, so
    that no new page shows them a supplier by accident (FR-047)."""
    brief = await store.find_one("briefs", {}) or {}
    plan = (brief.get("summary") or {}).get("plan") or {}
    products = await active_products(store)
    sources = await by_product(store, "product_sources", products)
    costs: dict[UUID, CostView] = {}
    if helper is None:
        numbers, own = await numbers_of(store), await by_product(store, "product_costs", products)
        news: dict[UUID, list[Record]] = {}
        for one in await store.find("source_changes", {"open": True}, limit=MOST * 4):
            news.setdefault(one["product_id"], []).append(one)
        for one in products:
            key = one["_id"]
            costs[key] = _cost_view(one, sources.get(key), own.get(key), numbers, news.get(key, []))
    names = await names_of(store)
    drafts = [p for p in products if p["status"] == "draft"]
    retiring = _retired(products)
    staying = [p for p in products if p not in retiring]
    questions: dict[str, list[str]] = {}
    for product in drafts:
        if "size" in product.get("needs", []):
            questions.setdefault(product["category"], []).append(product["name"])
    currency = plan.get("currency") or brief.get("currency") or "USD"
    # Without a plan, the owner has said already what kind of products it is.
    said = [{"name": brief["category"], "count": 0}] if brief.get("category") else []
    return CatalogView(
        version=catalog_version(products),
        currency=currency,
        plan_confirmed=bool(brief.get("summary_confirmed_at")),
        approved=bool(products) and not drafts,
        waiting=len(drafts),
        retiring=len(retiring),
        categories=[
            CategoryView(
                name=c["name"],
                planned=c["count"],
                found=sum(p["category"].casefold() == c["name"].casefold() for p in staying),
            )
            for c in plan.get("categories") or said
        ],
        questions=[SizeQuestion(category=c, products=names) for c, names in questions.items()],
        blocked_by=_blockers(staying, bool(questions), currency),
        products=[
            _product_view(p, sources.get(p["_id"]), names, helper, costs.get(p["_id"]))
            for p in products
        ],
    )


def _retired(products: Sequence[Record]) -> list[Record]:
    """Approved suggestions that a new full set of suggestions takes the place of."""
    if not any(p["status"] == "draft" and p.get("replaces") for p in products):
        return []
    return [p for p in products if p["status"] == "approved" and p.get("suggested")]


def _blockers(products: Sequence[Record], questions: bool, currency: str) -> list[str]:
    found = []
    if not products:
        found.append("Add at least one product.")
    if questions:
        found.append("Answer the questions about sizes.")
    if any(p["currency"] != currency for p in products):
        found.append(f"Some prices are not in {currency}. Remove those products, or edit them.")
    return found


# Routes


def _changed() -> AppError:
    return AppError(
        409,
        "products_changed",
        "The products changed since you opened them.",
        "Refresh the page and check them again.",
        work_saved=True,
    )


async def find_product_of(store: StoreData, product_id: str) -> Record:
    try:
        product = await store.find_one("products", {"_id": UUID(product_id), **ACTIVE})
    except ValueError:
        product = None
    if product is None:
        raise not_found()
    return product


@router.get("/products")
async def read(workspace: Workspace) -> CatalogView:
    return await view_catalog(workspace.store, workspace.helper)


@router.post("/products", status_code=201)
async def add(body: Content, workspace: Workspace) -> CatalogView:
    store = workspace.store
    await check_not_making(store)
    currency = await currency_by_hand(store)
    product = new_product(uuid4(), body, currency, await check_room(store))
    await give_slugs(store, [product])
    try:
        await store.insert("products", product)
    except DuplicateRecord:
        raise _changed() from None  # another product took the same address just now
    await check_products(store)
    return await view_catalog(store, workspace.helper)


@router.patch("/products/{product_id}")
async def edit(product_id: str, body: Edit, workspace: Workspace, user: CurrentUser) -> CatalogView:
    store = workspace.store
    await check_not_making(store)
    old = await find_product_of(store, product_id)
    currency = await currency_by_hand(store)
    needs = [] if body.no_sizes or has_size(o.model_dump() for o in body.options) else old["needs"]
    fields = fields_of(body, old)
    lowered, prices = old.get("lowered"), own_prices(fields)
    if lowered and lowered["kind"] == "sum" and lowered["value"] >= lowest(fields):
        raise AppError(
            409,
            "lowered_too_much",
            "This price is not higher than its discount.",
            "End the discount first, or choose a higher price.",
            work_saved=True,
        )
    new = {**old, **fields, "currency": currency}
    if price_changed(old, new):
        await ask_before_loss(store, [new], helper=workspace.helper, agreed=body.loss_agreed)
    now = datetime.now(UTC)
    changes = {
        **fields,
        "currency": currency,
        "needs": needs,
        "notes": [],
        "revision": body.revision + 1,
        "updated_at": now,
        "changed": {"user_id": user.id, "at": now},
    }
    update: Record = {"$set": changes}
    if prices != own_prices(old):
        update["$push"] = pushed(old, now)
    same = {"_id": old["_id"], "revision": body.revision, **ACTIVE}
    saved = await store.update_one("products", same, update)
    if saved is None:
        raise _changed()
    await check_products(store)
    return await view_catalog(store, workspace.helper)


@router.delete("/products/{product_id}")
async def remove(product_id: str, workspace: Workspace) -> CatalogView:
    store = workspace.store
    await check_not_making(store)
    product = await find_product_of(store, product_id)
    await store.update_one("products", {"_id": product["_id"]}, ARCHIVE)
    return await view_catalog(store, workspace.helper)


@router.post("/products/sizes")
async def answer_sizes(body: Sizes, workspace: Workspace) -> CatalogView:
    """Adds the sizes that the owner confirmed to every product of a category that needs them."""
    store = workspace.store
    await check_not_making(store)
    sizes = read_sizes(body.answer)
    if not sizes and not body.no_sizes:
        raise AppError(
            422,
            "sizes_unclear",
            "We could not read those sizes.",
            "Write them like S, M, L or 38 to 45.",
            fields={"answer": "Write the sizes like S, M, L or 38 to 45."},
        )
    for product in await store.find(
        "products", {"category": body.category, "needs": "size", **ACTIVE}, limit=MOST
    ):
        changes: Record = {"needs": [], "revision": product["revision"] + 1}
        if not body.no_sizes:
            changes.update(with_sizes(product, sizes))
        same = {"_id": product["_id"], "revision": product["revision"]}
        if await store.update_one("products", same, {"$set": changes}) is None:
            raise _changed()
    return await view_catalog(store, workspace.helper)


def with_sizes(product: Record, sizes: list[str]) -> Record:
    """The product's options and versions once its sizes are known."""
    others = product["options"][: MAX_OPTIONS - 1]
    options, choices = combine([{"name": SIZE, "values": sizes}, *others])

    def price(chosen: dict[str, str]) -> int:
        for variant in product["variants"]:
            if variant["choices"].items() <= chosen.items():
                return int(variant["price_minor"])
        return int(product["price_minor"])

    variants = [
        {"id": uuid4(), "choices": c, "price_minor": price(c), "availability": "available"}
        for c in choices
    ]
    return {"options": options, "variants": variants}


@router.post("/products/{product_id}/photo-rights")
async def confirm_photo(product_id: str, body: PhotoRights, workspace: Workspace) -> CatalogView:
    """A supplier's photo may be used only after the owner says that they may use it."""
    store = workspace.store
    product = await find_product_of(store, product_id)
    source = {"product_id": product["_id"], "photo_url": {"$type": "string"}}
    if await store.find_one("product_sources", source) is None:
        raise not_found()
    when = datetime.now(UTC) if body.confirmed else None
    stop = [] if body.confirmed else await supplier_photo_withdrawn(store, product)
    try:
        await store.save_together(
            Change("product_sources", source, {"$set": {"photo_rights_confirmed_at": when}}), *stop
        )
    except ConditionFailed:
        raise _changed() from None
    return await view_catalog(store, workspace.helper)


@router.post("/catalog/approve")
async def approve(body: Approval, workspace: Workspace, user: CurrentUser) -> CatalogView:
    """Makes exactly the products on screen part of the store."""
    store = workspace.store
    await check_not_making(store)
    subject = uuid5(NAMESPACE_URL, f"catalog/{body.version}")
    products = await active_products(store)
    if catalog_version(products) != body.version:
        if await store.find_one("approvals", {"subject_type": "catalog", "subject_id": subject}):
            return await view_catalog(store, workspace.helper)  # approved by an earlier click
        raise _changed()
    view = await view_catalog(store, workspace.helper)
    if view.blocked_by:
        raise AppError(
            409,
            "catalog_not_ready",
            "These products cannot be approved yet.",
            " ".join(view.blocked_by),
            work_saved=True,
        )
    if view.approved:
        return view
    drafts = [one for one in products if one["status"] == "draft"]
    await ask_before_loss(store, drafts, helper=workspace.helper, agreed=body.loss_agreed)
    now = datetime.now(UTC)
    approval = {
        "_id": uuid4(),
        "user_id": user.id,
        "subject_type": "catalog",
        "subject_id": subject,
        "decision": "approved",
        "created_at": now,
    }
    event = new_event(
        "approval.recorded", user_id=user.id, subject_type="catalog", subject_id=subject
    )
    retired = [p["_id"] for p in _retired(products)]
    # Each draft names the revision that was seen, so a change made just now stops everything.
    approved = [
        Change(
            "products",
            {"_id": p["_id"], "revision": p["revision"], "status": "draft"},
            {"$set": {"status": "approved", "replaces": False}},
            required=True,
        )
        for p in drafts
    ]
    try:
        await store.save_together(
            Insert("approvals", [approval]),
            Insert("events", [event]),
            Change("products", {"_id": {"$in": retired}}, ARCHIVE),
            *approved,
        )
    except DuplicateRecord:
        pass  # another click did the same thing first
    except ConditionFailed:
        raise _changed() from None
    await check_products(store)
    return await view_catalog(store, workspace.helper)
