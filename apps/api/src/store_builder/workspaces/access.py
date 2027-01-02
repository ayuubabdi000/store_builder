"""The ownership check every workspace route uses (NFR-002)."""

from dataclasses import dataclass, replace
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import User
from store_builder.core.config import Settings
from store_builder.core.database import AccountData, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.usage.limits import Allowance, allowance_of
from store_builder.workspaces.allowed import Part, may


@dataclass(frozen=True)
class OwnedWorkspace:
    record: Record
    store: StoreData
    helper: Record | None = None  # nothing for the owner

    def need_products_only(self, kind: str) -> None:
        """Helpers change pictures of products, and not the big ones of the store."""
        if self.helper is not None and kind != "product":
            raise only_owner()


def only_owner() -> AppError:
    return AppError(
        403,
        "only_owner",
        "Only the owner of this store can do this.",
        "Ask the owner, or go back to what you may do.",
        work_saved=True,
    )


async def owned_workspace(
    workspace_id: str, user: CurrentUser, accounts: Accounts, request: Request
) -> OwnedWorkspace:
    """The owner's own, or one in which this person helps. Helpers get only what is in the list."""
    try:
        parsed = UUID(workspace_id)
    except ValueError:
        raise not_found() from None
    record = await accounts.find_workspace(parsed, user.id)
    if record is not None:
        return OwnedWorkspace(record, accounts.open_store(record))
    record = await accounts.find_helped(parsed, user.id)
    if record is None:
        raise not_found()
    helper = record["helper"]
    parts: set[Part] = set()
    if helper["orders"]:
        parts.add("orders")
    if helper["products"]:
        parts.add("products")
    path = getattr(request.scope.get("route"), "path_format", "")
    if not may(frozenset(parts), request.method, path):
        raise only_owner()
    return OwnedWorkspace(record, accounts.open_store(record), helper)


# For what must also work while the store is being deleted.
LeavingWorkspace = Annotated[OwnedWorkspace, Depends(owned_workspace)]


def being_deleted() -> AppError:
    return AppError(
        409,
        "being_deleted",
        "This is being deleted, so nothing can be changed.",
        "Change your mind first. Then you can go on where you were.",
        work_saved=True,
    )


async def lasting_workspace(
    found: LeavingWorkspace, request: Request, user: CurrentUser
) -> OwnedWorkspace:
    found.store.people = (found.record["owner_id"], user.id)
    if request.method != "GET":
        if "deletion" in closed_for(found.record["store"]):
            raise being_deleted()
        share = await allowance(request, await payer(found, request, user))
        found.store.allowance = share and replace(share, agreed=_agreed(request))
    return found


def _agreed(request: Request) -> int | None:
    """The price that was on the button. It comes the same way for all kinds of work."""
    said = request.headers.get("x-credits", "")
    return int(said) if said.isascii() and said.isdigit() and len(said) < 10 else None


async def payer(found: OwnedWorkspace, request: Request, user: User) -> User:
    """Whose limits count. The work of helpers belongs to the owner."""
    if found.helper is None:
        return user
    accounts: AccountData = request.app.state.accounts
    owner = await accounts.about_user(found.record["owner_id"])
    if owner is None or "blocked" in owner:
        raise only_owner()
    return User(id=owner["_id"], email=owner["email"])


async def allowance(request: Request, user: User) -> Allowance | None:
    """What this owner may use."""
    settings: Settings = request.app.state.settings
    return await allowance_of(settings, request.app.state.usage, user.id, user.email)


async def know_what_is_paid(found: OwnedWorkspace, request: Request, user: User) -> None:
    """For a page that only reads, and says what somebody without a plan can do."""
    found.store.allowance = await allowance(request, await payer(found, request, user))


def closed_for(store: Record) -> list[str]:
    return list(store.get("closed_for") or [])


Workspace = Annotated[OwnedWorkspace, Depends(lasting_workspace)]
