"""The ownership check every workspace route uses (NFR-002)."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import User
from store_builder.core.config import Settings
from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.usage.limits import Allowance, allowance_of


@dataclass(frozen=True)
class OwnedWorkspace:
    record: Record
    store: StoreData


async def owned_workspace(
    workspace_id: str, user: CurrentUser, accounts: Accounts
) -> OwnedWorkspace:
    try:
        parsed = UUID(workspace_id)
    except ValueError:
        raise not_found() from None
    record = await accounts.find_workspace(parsed, user.id)
    if record is None:
        raise not_found()
    return OwnedWorkspace(record, accounts.open_store(record))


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
    if request.method != "GET":
        if "deletion" in closed_for(found.record["store"]):
            raise being_deleted()
        found.store.allowance = await allowance(request, user)
    return found


async def allowance(request: Request, user: User) -> Allowance | None:
    """What this owner may use."""
    settings: Settings = request.app.state.settings
    return await allowance_of(settings, request.app.state.usage, user.id, user.email)


def closed_for(store: Record) -> list[str]:
    return list(store.get("closed_for") or [])


Workspace = Annotated[OwnedWorkspace, Depends(lasting_workspace)]
