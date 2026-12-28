"""Inviting, changing, and removing helpers of a store (006, FR-522 to FR-524)."""

import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal, Self
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response
from pydantic import Field, model_validator

from store_builder.accounts.links import link_over
from store_builder.accounts.password import Password, confirm_password
from store_builder.agents.schemas import Strict
from store_builder.auth import service
from store_builder.auth.routes import (
    Accounts,
    CurrentUser,
    Email,
    NewPassword,
    begin_session,
    visitor,
)
from store_builder.auth.service import User
from store_builder.core.config import Settings
from store_builder.core.database import (
    AccountData,
    DuplicateRecord,
    HelperData,
    Language,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.trust.terms import check
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.names import FORMER

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/helpers", tags=["helpers"])
# Under /auth, because somebody without an account opens these.
invitation_router = APIRouter(prefix="/auth/helper", tags=["helpers"])
MOST = 5
LASTS = timedelta(days=7)


class Parts(Strict):
    orders: bool
    products: bool

    @model_validator(mode="after")
    def something(self) -> Self:
        if not (self.orders or self.products):
            raise ValueError("Choose what this person may do.")
        return self


class Invite(Parts, Password):
    email: Email


class HelperView(Strict):
    id: UUID
    email: str
    orders: bool
    products: bool
    state: Literal["invited", "works"]
    expires_at: datetime | None  # of an invitation


class HelpersView(Strict):
    most: int
    helpers: list[HelperView]
    link: str | None = None  # of the new invitation, shown once


async def _view(store: StoreData, link: str | None = None) -> HelpersView:
    query = {"state": {"$in": ["invited", "works"]}}
    found = await store.find("helpers", query, sort=[("invited_at", 1)], limit=MOST * 2)
    return HelpersView(
        most=MOST,
        link=link,
        helpers=[
            HelperView(
                id=one["_id"],
                email=one.get("email", FORMER),
                orders=one["orders"],
                products=one["products"],
                state=one["state"],
                expires_at=one.get("expires_at"),
            )
            for one in found
        ],
    )


@router.get("")
async def read(workspace: Workspace) -> HelpersView:
    return await _view(workspace.store)


@router.post("", status_code=201)
async def invite(
    body: Invite, workspace: Workspace, user: CurrentUser, accounts: Accounts, request: Request
) -> HelpersView:
    """The owner hands the link over. Inviting the same person again makes a new one."""
    store, now = workspace.store, datetime.now(UTC)
    await confirm_password(accounts, user, body.password)
    if body.email == user.email:
        raise AppError(409, "yourself", "This is your own address.", "Choose another one.")
    old = await store.find_one("helpers", {"email": body.email})
    if old and old["state"] == "works":
        raise AppError(
            409, "helps_already", "This person helps you already.", "Change below what they may do."
        )
    here = await store.find("helpers", {"state": {"$in": ["invited", "works"]}}, limit=MOST + 1)
    if len([one for one in here if one["_id"] != (old or {}).get("_id")]) >= MOST:
        raise AppError(
            409, "too_many_helpers", f"A store can have at most {MOST} helpers.",
            "Remove somebody first.", work_saved=True,
        )  # fmt: skip
    key = secrets.token_urlsafe(32)
    fields = {
        "orders": body.orders,
        "products": body.products,
        "state": "invited",
        "token_hash": service.hash_token(key),
        "expires_at": now + LASTS,
        "invited_at": now,
    }
    if old:
        await store.update_one("helpers", {"_id": old["_id"]}, {"$set": fields})
    else:
        try:
            await store.insert("helpers", {"_id": uuid4(), "email": body.email, **fields})
        except DuplicateRecord:
            raise _changed() from None
    settings: Settings = request.app.state.settings
    logger.info("helper invited", extra={"store_id": store.store_id, "user_id": user.id})
    return await _view(store, f"{settings.workspace_origin}/helper#{key}")


@router.put("/{helper_id}")
async def change(helper_id: UUID, body: Parts, workspace: Workspace) -> HelpersView:
    """It counts from the next page that they open."""
    here = {"_id": helper_id, "state": {"$in": ["invited", "works"]}}
    saved = await workspace.store.update_one("helpers", here, {"$set": body.model_dump()})
    if saved is None:
        raise not_found()
    return await _view(workspace.store)


@router.delete("/{helper_id}")
async def remove(helper_id: UUID, workspace: Workspace, user: CurrentUser) -> HelpersView:
    """From this moment they have no access. What they did keeps their name."""
    store = workspace.store
    found = await store.find_one("helpers", {"_id": helper_id})
    if found is None or found["state"] == "removed":
        raise not_found()
    if found["state"] == "invited" and "user_id" not in found:
        await store.delete("helpers", {"_id": helper_id, "state": "invited"})
    else:
        gone = {"token_hash": "", "expires_at": ""}
        change = {"$set": {"state": "removed"}, "$unset": gone}
        await store.update_one("helpers", {"_id": helper_id}, change)
    logger.info("helper removed", extra={"store_id": store.store_id, "user_id": user.id})
    return await _view(store)


def _changed() -> AppError:
    return AppError(
        409, "changed", "This changed in another window.", "Load the page again.", work_saved=True
    )


# For the person who was invited


class Key(Strict):
    key: str = Field(min_length=1, max_length=200)


class Invitation(Strict):
    email: str
    store: str
    orders: bool
    products: bool
    has_account: bool


class Join(Key):
    password: NewPassword
    language: Language = "en"
    terms: str | None = Field(None, max_length=40)
    adult: bool = False


class Joined(Strict):
    workspace_id: UUID


def _helpers(request: Request) -> HelperData:
    found: HelperData = request.app.state.helpers
    return found


async def _open(request: Request, accounts: AccountData, key: str) -> Record:
    await service.limit_attempts(accounts, ("link", visitor(request), 200))
    found = await _helpers(request).invitation(service.hash_token(key), datetime.now(UTC))
    if found is None:
        raise link_over()
    return found


@invitation_router.post("/look")
async def look(body: Key, request: Request, accounts: Accounts) -> Invitation:
    """What an invitation is for. It can still be used afterwards."""
    found = await _open(request, accounts, body.key)
    account = await accounts.find_user_by_email(found["email"])
    return Invitation(
        email=found["email"],
        store=found["store"],
        orders=found["orders"],
        products=found["products"],
        has_account=account is not None and not account.get("waiting"),
    )


@invitation_router.post("/accept")
async def accept(body: Key, user: CurrentUser, request: Request, accounts: Accounts) -> Joined:
    """For somebody who has an account already, and is signed in with it."""
    found = await _open(request, accounts, body.key)
    if found["email"] != user.email:
        raise AppError(
            403, "for_somebody_else", f"This invitation is for {found['email']}.",
            "Sign in with that address.",
        )  # fmt: skip
    return await _join(request, found, user.id)


@invitation_router.post("/join", status_code=201)
async def join(body: Join, request: Request, response: Response, accounts: Accounts) -> Joined:
    """Makes an account that can only help. For own stores, they need an own invitation."""
    found = await _open(request, accounts, body.key)
    settings: Settings = request.app.state.settings
    terms = check(settings, body.terms, body.adult)
    record = await service.new_user(found["email"], body.password, body.language, terms)
    if not settings.may_join(found["email"]) or settings.allowed_emails.strip():
        record["helper_only"] = True
    try:
        await accounts.create_user(record)
    except DuplicateRecord:
        raise AppError(
            409, "has_account", "There is an account with this address already.",
            "Sign in, then open the invitation again.",
        ) from None  # fmt: skip
    joined = await _join(request, found, record["_id"])
    user = User(id=record["_id"], email=record["email"])
    await begin_session(request, response, accounts, user)
    logger.info("helper joined", extra={"user_id": user.id})
    return joined


async def _join(request: Request, found: Record, user_id: UUID) -> Joined:
    if not await _helpers(request).join(found["_id"], found["token_hash"], user_id):
        raise link_over()
    return Joined(workspace_id=found["workspace_id"])
