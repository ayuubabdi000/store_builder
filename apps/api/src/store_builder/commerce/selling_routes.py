"""The page "Payment and delivery" of a store's admin (contracts/owner-api.md)."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import BeforeValidator, Field, field_validator

from store_builder.accounts.password import confirm_password
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.commerce.known import ForSelling, for_selling
from store_builder.commerce.products import ACTIVE
from store_builder.commerce.selling import (
    MOST_AREAS,
    MOST_METHODS,
    Area,
    Collect,
    Method,
    Missing,
    Real,
    Tax,
    clean_returns,
    incomplete,
    is_real,
    missing_parts,
    takes,
    ways,
    with_ids,
)
from store_builder.core.database import (
    AccountData,
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Record,
    StoreChange,
    StoreData,
)
from store_builder.core.errors import AppError
from store_builder.core.events import new_event
from store_builder.mail.messages import tell
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/selling", tags=["selling"])


class SellingView(Strict):
    methods: list[Method]
    areas: list[Area]
    collect: Collect
    returns: str
    return_days: int
    pay_hours: int
    tax: Tax
    revision: int
    currency: str
    real: Real | None
    missing: list[Missing]
    takes: Literal["tests", "real", "nothing", "example"]  # the version that shoppers see
    suggested: ForSelling  # what the owner has said elsewhere. Nothing of it is saved.


class Delivery(Strict):
    areas: list[Area] = Field(max_length=MOST_AREAS)
    collect: Collect
    returns: Annotated[str, BeforeValidator(clean_returns), Field(max_length=2000)]
    return_days: int = Field(ge=0, le=60)
    pay_hours: int = Field(ge=6, le=168)
    revision: int = Field(ge=0)

    @field_validator("areas")
    @classmethod
    def differ(cls, areas: list[Area]) -> list[Area]:
        if len({one.name.casefold() for one in areas}) != len(areas):
            raise ValueError("Give each area a different name.")
        return areas


class TaxOf(Tax):
    revision: int = Field(ge=0)


class Methods(Strict):
    methods: list[Method] = Field(max_length=MOST_METHODS)
    password: str = Field(min_length=1, max_length=128)
    revision: int = Field(ge=0)

    @field_validator("methods")
    @classmethod
    def cash_once(cls, methods: list[Method]) -> list[Method]:
        if sum(one.kind == "cash" for one in methods) > 1:
            raise ValueError("Cash is needed only once.")
        return methods


async def _confirmed(accounts: AccountData, user_id: UUID) -> bool:
    return "confirmed_at" in (await accounts.about_user(user_id) or {})


async def _currency(store: StoreData) -> str:
    product = await store.find_one("products", ACTIVE)
    brief = await store.find_one("briefs", {}) or {}
    return str((product or brief).get("currency") or "USD")


async def _view(store: StoreData, accounts: AccountData, user_id: UUID) -> SellingView:
    selling, about = await ways(store), await store.about()
    same = ("collect", "returns", "return_days", "pay_hours", "tax", "revision")
    return SellingView(
        methods=[Method(**one) for one in selling["methods"]],
        areas=[Area(**one) for one in selling["areas"]],
        **{name: selling[name] for name in same},
        currency=await _currency(store),
        real=Real(**about["real"]) if about.get("real") else None,
        missing=missing_parts(selling, about, await _confirmed(accounts, user_id)),
        takes=await takes(store),
        suggested=await for_selling(store, accounts, user_id),
    )


@router.get("")
async def read(workspace: Workspace, user: CurrentUser, accounts: Accounts) -> SellingView:
    return await _view(workspace.store, accounts, user.id)


async def _save(
    store: StoreData, seen: int, part: str, user_id: UUID, change: Callable[[Record], Record]
) -> bool:
    """Saves one part. False if it is the same as before."""
    old = await ways(store)
    fields = change(old)
    if old["revision"] != seen:
        raise _changed()
    if all(old[name] == value for name, value in fields.items()):
        return False
    about = await store.about()
    # The email address was confirmed before the store became real.
    if is_real(about) and missing_parts({**old, **fields}, about, confirmed=True):
        raise AppError(
            409,
            "selling_needed",
            "A store with real orders needs a way to pay, a way to get the products, and a text "
            "about returns.",
            "Add another one first, or stop real orders.",
            work_saved=True,
        )
    new = {**old, **fields, "revision": seen + 1, "updated_at": datetime.now(UTC)}
    event = new_event("selling.changed", user_id=user_id, part=part)
    try:
        await store.save_together(
            Insert("selling", [{**new, "_id": uuid4()}])
            if seen == 0
            else Change(
                "selling",
                {"revision": seen},
                {"$set": {**fields, "revision": new["revision"], "updated_at": new["updated_at"]}},
                required=True,
            ),
            Insert("events", [event]),
        )
    except (ConditionFailed, DuplicateRecord):
        raise _changed() from None
    return True


def _changed() -> AppError:
    return AppError(
        409,
        "selling_changed",
        "This was changed in another window.",
        "Look at it again, then change it.",
        work_saved=True,
    )


@router.put("")
async def save_delivery(
    body: Delivery, workspace: Workspace, user: CurrentUser, accounts: Accounts
) -> SellingView:
    def change(old: Record) -> Record:
        same = body.model_dump(exclude={"areas", "revision"})
        return {**same, "areas": with_ids(body.areas, old["areas"])}

    await _save(workspace.store, body.revision, "delivery", user.id, change)
    return await _view(workspace.store, accounts, user.id)


@router.put("/tax")
async def save_tax(
    body: TaxOf, workspace: Workspace, user: CurrentUser, accounts: Accounts
) -> SellingView:
    """For orders from now on. Those that are there keep their rate."""

    def change(old: Record) -> Record:
        return {"tax": body.model_dump(exclude={"revision"})}

    await _save(workspace.store, body.revision, "tax", user.id, change)
    return await _view(workspace.store, accounts, user.id)


@router.put("/methods")
async def save_methods(
    body: Methods, workspace: Workspace, user: CurrentUser, accounts: Accounts, request: Request
) -> SellingView:
    """Whoever gets into an account would change the number first. So it asks for the password."""
    await confirm_password(accounts, user, body.password)

    def change(old: Record) -> Record:
        return {"methods": with_ids(body.methods, old["methods"])}

    if await _save(workspace.store, body.revision, "methods", user.id, change):
        await tell(request, "payment_changed", user.email, user.id)
    return await _view(workspace.store, accounts, user.id)


@router.post("/ask")
async def ask(workspace: Workspace, user: CurrentUser, accounts: Accounts) -> SellingView:
    """Asks the operator. Until there is a yes, every order stays a test."""
    store = workspace.store
    about = await store.about()
    before = about.get("real")
    state = (before or {}).get("state")
    if state in ("asked", "given"):
        waits = state == "asked"
        raise AppError(
            409,
            "already_asked" if waits else "already_given",
            "You have asked already." if waits else "Your store may take real orders already.",
            "You get an answer here." if waits else "Nothing else is needed.",
            work_saved=True,
        )
    if missing := missing_parts(await ways(store), about, await _confirmed(accounts, user.id)):
        raise incomplete(missing)
    asked = {"state": "asked", "asked_at": datetime.now(UTC)}
    await _set_real(store, before, asked, new_event("real.asked", user_id=user.id))
    return await _view(store, accounts, user.id)


@router.delete("/real", status_code=204)
async def end(workspace: Workspace, user: CurrentUser) -> None:
    """The store takes no real orders any more. Those that are there go on."""
    store = workspace.store
    if before := (await store.about()).get("real"):
        event = new_event("real.decided", user_id=user.id, decision="ended")
        await _set_real(store, before, None, event)


async def _set_real(
    store: StoreData, before: Record | None, after: Record | None, event: Record
) -> None:
    try:
        await store.save_together(
            StoreChange({"real": after}, when={"real": before}), Insert("events", [event])
        )
    except ConditionFailed:
        raise _changed() from None
