"""Creates and lists workspaces. Each one has exactly one store and one brief."""

import secrets
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel

from store_builder.core.database import AccountData, LimitReached, Record, Take
from store_builder.usage.limits import Allowance, limit_reached, month_of
from store_builder.workspaces.access import closed_for

NO_NAME = "New store"  # until its brand has one (009, FR-805)


class Helps(BaseModel):
    orders: bool
    products: bool


class WorkspaceView(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    store_status: str
    closed_for: list[str]  # why shoppers cannot open it. Empty for an open store.
    delete_at: datetime | None = None
    helps: Helps | None = None  # nothing for the owner
    way: Literal["own", "idea"] = "idea"


class WorkspaceListItem(WorkspaceView):
    brief_submitted: bool
    server_lost: bool = False  # it is published, and cannot be opened at the moment


def view(record: Record) -> WorkspaceView:
    helper = record.get("helper")
    return WorkspaceView(
        id=record["_id"],
        name=record["name"],
        created_at=record["created_at"],
        store_status=record["store"]["status"],
        closed_for=closed_for(record["store"]),
        delete_at=record.get("delete_at"),
        way=record["store"].get("way", "idea"),
        helps=Helps(orders=helper["orders"], products=helper["products"]) if helper else None,
    )


async def create_workspace(
    accounts: AccountData,
    owner_id: UUID,
    name: str,
    allowance: Allowance | None = None,
    way: str = "idea",
) -> WorkspaceView:
    now = datetime.now(UTC)
    workspace: Record = {"_id": uuid4(), "owner_id": owner_id, "name": name, "created_at": now}
    store: Record = {
        "_id": uuid4(),
        "workspace_id": workspace["_id"],
        "public_id": secrets.token_urlsafe(12),
        "status": "draft",
        "public_access": False,
        "created_at": now,
        **({"way": way} if way == "own" else {}),
    }
    # Whoever has a store already sells in the same country, unless they say something else.
    before = next(iter(await accounts.other_stores(owner_id)), {}).get("brief", {})
    same = {name: before[name] for name in ("country", "currency") if before.get(name)}
    brief: Record = {"_id": uuid4(), "store_id": store["_id"], "updated_at": now, **same}
    within = Take(owner_id, month_of(now), {}, allowance.limits) if allowance else None
    try:
        await accounts.create_workspace(workspace, store, brief, within)
    except LimitReached as reached:
        raise limit_reached(reached) from None
    return view({**workspace, "store": store})


async def list_workspaces(accounts: AccountData, owner_id: UUID) -> list[WorkspaceListItem]:
    """The own ones first, then those of others in which this person helps."""
    records = [*await accounts.list_workspaces(owner_id), *await accounts.list_helped(owner_id)]
    lost = await accounts.on_lost_servers([record["store"]["_id"] for record in records])
    return [
        WorkspaceListItem(
            **view(record).model_dump(),
            brief_submitted=bool(record.get("brief", {}).get("submitted_at")),
            server_lost=record["store"]["_id"] in lost,
        )
        for record in records
    ]
