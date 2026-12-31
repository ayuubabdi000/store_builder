"""Deleting a store at once, confirmed with a link in an email (013, FR-1211 to FR-1219).

It needs the store's name, the password, the code of a second step if there is one, the link, and a
last button while signed in as the owner. Everything is checked again at that button, because an
hour can pass in between. The deleting itself is the one that exists.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.accounts.deleting import DeleteStore, need_name, stop_work
from store_builder.accounts.links import link_over
from store_builder.accounts.password import confirm_password
from store_builder.agents.schemas import Strict
from store_builder.auth import second
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import User, hash_token, limit_attempts
from store_builder.core.config import Settings
from store_builder.core.database import AccessData, LeavingData, Record, SilentData, TrustData
from store_builder.core.errors import AppError
from store_builder.mail.messages import mail_works, tell
from store_builder.workspaces.access import LeavingWorkspace, OwnedWorkspace, closed_for

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/deletion/now", tags=["deleting"])
AFTER_NEW_ADDRESS = timedelta(days=7)  # so that a thief cannot send the link to themselves
MOST = 5  # emails in 15 minutes
SHOWN = 20  # open orders that are named
Why = Literal[
    "no_mail",
    "blocked",
    "reported",
    "open_orders",
    "not_confirmed",
    "address_silent",
    "address_new",
]
SAYS: dict[Why, str] = {
    "no_mail": "Store Builder cannot send emails yet.",
    "blocked": "This store is blocked.",
    "reported": "Somebody has reported this store, and that is not decided yet.",
    "open_orders": "Real orders are still open.",
    "not_confirmed": "Your email address is not confirmed yet.",
    "address_silent": "Our emails do not reach you.",
    "address_new": "Your email address changed a few days ago.",
}


class Closed(Strict):
    why: Why
    orders: list[int] = Field(default_factory=list)  # their numbers
    until: datetime | None = None


class NowView(Strict):
    closed: list[Closed]  # empty: it is possible
    name: str
    products: int
    orders: int
    receipts: int
    code_needed: bool


class DeleteNow(DeleteStore):
    code: second.Code | None = None


class LastButton(Strict):
    key: str = Field(min_length=1, max_length=200)


async def _closed(workspace: OwnedWorkspace, user: User, request: Request) -> list[Closed]:
    """Every reason, so that nobody finds them one after the other."""
    record, store = workspace.record["store"], workspace.store
    access: AccessData = request.app.state.access
    found: list[Closed] = []
    if not mail_works(request):
        found.append(Closed(why="no_mail"))
    if "operator" in closed_for(record) or "blocked" in record:
        found.append(Closed(why="blocked"))
    trust: TrustData = request.app.state.trust
    if await trust.is_reported(store.store_id):
        found.append(Closed(why="reported"))
    waits = {"is_test": False, "state": "new"}
    if open_ones := await store.find("orders", waits, sort=[("number", 1)], limit=SHOWN):
        found.append(Closed(why="open_orders", orders=[one["number"] for one in open_ones]))
    about: Record = await access.user({"_id": user.id}) or {}
    if "confirmed_at" not in about:
        found.append(Closed(why="not_confirmed"))
    silent: SilentData = request.app.state.silent
    if await silent.about(user.email):
        found.append(Closed(why="address_silent"))
    changed = about.get("email_changed_at")
    if changed and datetime.now(UTC) - changed < AFTER_NEW_ADDRESS:
        found.append(Closed(why="address_new", until=changed + AFTER_NEW_ADDRESS))
    return found


async def _need_open(workspace: OwnedWorkspace, user: User, request: Request) -> None:
    if found := await _closed(workspace, user, request):
        raise AppError(
            409,
            "delete_now_closed",
            f"This store cannot be deleted at once. {SAYS[found[0].why]}",
            "You can delete it in 14 days, as always.",
            work_saved=True,
        )


@router.get("")
async def read(workspace: LeavingWorkspace, user: CurrentUser, request: Request) -> NowView:
    store = workspace.store
    brand = await store.find("brand_profiles", {}, sort=[("revision", -1)], limit=1)

    async def many(collection: str) -> int:
        found = await store.aggregate(collection, [{"$count": "n"}])
        return int(found[0]["n"]) if found else 0

    accounts: Accounts = request.app.state.accounts
    return NowView(
        closed=await _closed(workspace, user, request),
        name=brand[0]["name"] if brand else workspace.record["name"],
        products=await many("products"),
        orders=await many("orders"),
        receipts=await many("receipts"),
        code_needed=second.is_on(await accounts.about_user(user.id)),
    )


@router.post("", status_code=202)
async def ask(
    body: DeleteNow,
    workspace: LeavingWorkspace,
    user: CurrentUser,
    accounts: Accounts,
    request: Request,
) -> None:
    """Sends the link. Nothing about the store changes."""
    await _need_open(workspace, user, request)
    await need_name(workspace, body.name)
    await confirm_password(accounts, user, body.password)
    settings: Settings = request.app.state.settings
    await second.confirm_code(accounts, settings, user.id, body.code)
    await limit_attempts(accounts, ("delete-now", str(user.id), MOST))
    await tell(request, "delete_store", user.email, user.id, workspace.store.store_id)
    logger.info("deleting at once was asked for", extra={"store_id": workspace.store.store_id})


@router.post("/confirm", status_code=202)
async def confirm(
    body: LastButton, workspace: LeavingWorkspace, user: CurrentUser, request: Request
) -> None:
    """The last button. From here on, nobody can bring the store back."""
    access: AccessData = request.app.state.access
    leaving: LeavingData = request.app.state.leaving
    store_id, now = workspace.store.store_id, datetime.now(UTC)
    link = await access.find_link(hash_token(body.key), now)
    if link is None or link["kind"] != "delete_store":
        raise link_over()
    if link.get("user_id") != user.id or link.get("on_store") != store_id:
        raise AppError(
            403,
            "not_your_link",
            "This link belongs to another store or another person.",
            "Open the newest email about this store, and sign in as its owner.",
        )
    await _need_open(workspace, user, request)
    await stop_work(workspace.store, user.id)
    if not await leaving.delete_now(store_id, link["token_hash"], user.id, now):
        raise link_over()
    # Somebody could have ordered at the same moment. Now the store is closed, so nobody else can.
    waits = {"is_test": False, "state": "new"}
    if await workspace.store.find_one("orders", waits):
        await leaving.withdraw(store_id)
        await _need_open(workspace, user, request)
    settings: Settings = request.app.state.settings
    await _tell_the_operator(access, settings, store_id)
    await access.note("store_deleted_now", on_store=store_id)
    logger.info("store is deleted at once", extra={"store_id": store_id})


async def _tell_the_operator(access: AccessData, settings: Settings, store_id: UUID) -> None:
    """Only a number, for a restore on a new server (013, R8)."""
    email = settings.operator_account.strip().lower()
    operator = await access.user({"email": email}) if email else None
    if operator:
        await access.tell("gone_for_operator", email, operator["_id"], store_id)
