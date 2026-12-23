"""Creates and lists workspaces. Each one has exactly one store and one brief."""

import secrets
from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel

from store_builder.core.database import AccountData, Record


class WorkspaceView(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    store_status: str


class WorkspaceListItem(WorkspaceView):
    brief_submitted: bool


def view(record: Record) -> WorkspaceView:
    return WorkspaceView(
        id=record["_id"],
        name=record["name"],
        created_at=record["created_at"],
        store_status=record["store"]["status"],
    )


async def create_workspace(accounts: AccountData, owner_id: UUID, name: str) -> WorkspaceView:
    now = datetime.now(UTC)
    workspace: Record = {"_id": uuid4(), "owner_id": owner_id, "name": name, "created_at": now}
    store: Record = {
        "_id": uuid4(),
        "workspace_id": workspace["_id"],
        "public_id": secrets.token_urlsafe(12),
        "status": "draft",
        "public_access": False,
        "created_at": now,
    }
    brief: Record = {"_id": uuid4(), "store_id": store["_id"], "updated_at": now}
    await accounts.create_workspace(workspace, store, brief)
    return view({**workspace, "store": store})


async def list_workspaces(accounts: AccountData, owner_id: UUID) -> list[WorkspaceListItem]:
    return [
        WorkspaceListItem(
            **view(record).model_dump(),
            brief_submitted=bool(record.get("brief", {}).get("submitted_at")),
        )
        for record in await accounts.list_workspaces(owner_id)
    ]
