"""The ownership check every workspace route uses (NFR-002)."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends

from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.core.database import Record, StoreData
from store_builder.core.errors import not_found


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


Workspace = Annotated[OwnedWorkspace, Depends(owned_workspace)]
