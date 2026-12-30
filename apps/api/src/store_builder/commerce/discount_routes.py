"""The owner's discounts: lowered prices and codes (006, FR-509, FR-510)."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Self
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import AwareDatetime, BeforeValidator, Field, model_validator

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.codes import plain_word
from store_builder.commerce.lowering import lowest, pushed
from store_builder.commerce.products import (
    ACTIVE,
    CatalogView,
    active_products,
    find_product_of,
    view_catalog,
)
from store_builder.core.database import DuplicateRecord, Record
from store_builder.core.errors import AppError, not_found
from store_builder.sourcing.losses import ask_before_loss
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["discounts"])
LOSS = {"loss_agreed"}  # the sum of all losses that the owner has read. It is not kept.
LONGEST = timedelta(days=366)
MOST_CODES = 100


class Time(Strict):
    kind: Literal["percent", "sum"]
    value: int = Field(ge=1, le=100_000_000)
    begins: AwareDatetime
    ends: AwareDatetime
    loss_agreed: int | None = None

    @model_validator(mode="after")
    def fits(self) -> Self:
        if self.kind == "percent" and self.value > 90:
            raise ValueError("At most 90 percent.")
        if not self.begins < self.ends <= datetime.now(UTC) + LONGEST:
            raise ValueError("The end must be after the beginning, and within a year.")
        if self.ends <= datetime.now(UTC):
            raise ValueError("The end is over already.")
        return self


@router.put("/products/{product_id}/lowered")
async def lower_price(
    product_id: str, body: Time, workspace: Workspace, user: CurrentUser
) -> CatalogView:
    """Begins and ends by itself. The next one replaces it."""
    store, now = workspace.store, datetime.now(UTC)
    product = await find_product_of(store, product_id)
    if body.kind == "sum" and body.value >= lowest(product):
        raise AppError(
            422,
            "invalid_input",
            "Some details need fixing.",
            "Choose a sum that is smaller than the price.",
            fields={"value": "Choose a sum that is smaller than the price."},
        )
    new = {**product, "lowered": body.model_dump(exclude=LOSS)}
    await ask_before_loss(store, [new], helper=workspace.helper, agreed=body.loss_agreed)
    await store.update_one(
        "products",
        {"_id": product["_id"], **ACTIVE},
        {
            "$set": {
                "lowered": new["lowered"],
                "changed": {"user_id": user.id, "at": now},
            },
            "$push": pushed(product, now),
        },
    )
    return await view_catalog(store, workspace.helper)


@router.delete("/products/{product_id}/lowered")
async def usual_price(product_id: str, workspace: Workspace) -> CatalogView:
    store = workspace.store
    product = await find_product_of(store, product_id)
    if "lowered" in product:
        await store.update_one(
            "products",
            {"_id": product["_id"], **ACTIVE},
            {"$unset": {"lowered": ""}, "$push": pushed(product, datetime.now(UTC))},
        )
    return await view_catalog(store, workspace.helper)


class Rules(Time):
    smallest_minor: int = Field(0, ge=0, le=100_000_000)
    most_uses: int | None = Field(None, ge=1, le=100_000)
    once_each: bool = False  # for each phone number. Only real orders have one.
    on: bool = True


class NewCode(Rules):
    word: Annotated[str, BeforeValidator(lambda v: plain_word(v) if isinstance(v, str) else v)] = (
        Field(pattern=r"^[A-Z0-9]{3,20}$")
    )


class ChangedCode(Rules):
    revision: int = Field(ge=1)


class CodeView(Strict):
    id: UUID
    word: str
    kind: Literal["percent", "sum"]
    value: int
    begins: datetime
    ends: datetime
    smallest_minor: int
    most_uses: int | None
    once_each: bool
    on: bool
    used: int
    revision: int


class CodesView(Strict):
    currency: str
    codes: list[CodeView]
    lowered: int  # how many products have a lowered price now or soon


async def _view(workspace: Workspace) -> CodesView:
    store, now = workspace.store, datetime.now(UTC)
    found = await store.find("codes", {}, sort=[("created_at", -1), ("_id", 1)], limit=MOST_CODES)
    product = await store.find_one("products", ACTIVE)
    brief = await store.find_one("briefs", {}) or {}
    lowered = await store.find("products", {**ACTIVE, "lowered.ends": {"$gt": now}}, limit=300)
    names = set(CodeView.model_fields) - {"id"}
    return CodesView(
        currency=str((product or brief).get("currency") or "USD"),
        codes=[CodeView(id=one["_id"], **{name: one[name] for name in names}) for one in found],
        lowered=len(lowered),
    )


async def _ask(workspace: Workspace, body: Rules) -> None:
    """A code counts for every product, so all of them are looked at."""
    if body.on:
        products = await active_products(workspace.store)
        await ask_before_loss(
            workspace.store,
            products,
            helper=workspace.helper,
            agreed=body.loss_agreed,
            code=body.model_dump(),
        )


@router.get("/codes")
async def codes(workspace: Workspace) -> CodesView:
    return await _view(workspace)


@router.post("/codes", status_code=201)
async def add_code(body: NewCode, workspace: Workspace) -> CodesView:
    store = workspace.store
    if len(await store.find("codes", {}, limit=MOST_CODES)) >= MOST_CODES:
        raise AppError(
            409, "too_many_codes", f"A store can have at most {MOST_CODES} codes.",
            "Change an old one instead.", work_saved=True,
        )  # fmt: skip
    await _ask(workspace, body)
    record: Record = {
        "_id": uuid4(), **body.model_dump(exclude=LOSS), "used": 0, "revision": 1,
        "created_at": datetime.now(UTC),
    }  # fmt: skip
    try:
        await store.insert("codes", record)
    except DuplicateRecord:
        raise AppError(
            409, "word_taken", "You have a code with this word already.", "Choose another word.",
            work_saved=True,
        ) from None  # fmt: skip
    return await _view(workspace)


@router.put("/codes/{code_id}")
async def change_code(code_id: UUID, body: ChangedCode, workspace: Workspace) -> CodesView:
    """Orders that are placed already stay as they are. The word stays too."""
    store = workspace.store
    if await store.find_one("codes", {"_id": code_id}) is None:
        raise not_found()
    await _ask(workspace, body)
    saved = await store.update_one(
        "codes",
        {"_id": code_id, "revision": body.revision},
        {"$set": {**body.model_dump(exclude=LOSS), "revision": body.revision + 1}},
    )
    if saved is None:
        raise AppError(
            409, "changed", "This changed in another window.", "Load the page again.",
            work_saved=True,
        )  # fmt: skip
    return await _view(workspace)
