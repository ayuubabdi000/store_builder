"""Taking a store offline, and putting it back (FR-308)."""

import logging

from fastapi import APIRouter, Request

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.core.config import Settings
from store_builder.core.database import LeavingData, LimitReached
from store_builder.core.errors import AppError
from store_builder.core.events import new_event
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.trust.contact import need_contact
from store_builder.usage.limits import Allowance, limit_reached, no_plan
from store_builder.workspaces.access import OwnedWorkspace, Workspace, closed_for

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["closing"])


class ClosedView(Strict):
    closed_for: list[str]


def _published(workspace: OwnedWorkspace) -> None:
    if not workspace.record["store"]["public_access"]:
        raise AppError(
            409,
            "never_published",
            "This store was never online.",
            "Publish it first.",
            work_saved=True,
        )


async def _view(workspace: OwnedWorkspace) -> ClosedView:
    return ClosedView(closed_for=closed_for(await workspace.store.about()))


@router.post("/offline")
async def take_offline(workspace: Workspace, user: CurrentUser, request: Request) -> ClosedView:
    """Shoppers cannot open it any more. The owner still has everything."""
    _published(workspace)
    leaving: LeavingData = request.app.state.leaving
    event = new_event("store.closed", user_id=user.id, reason="owner")
    if await leaving.close(workspace.store.store_id, "owner", event):
        logger.info("store taken offline", extra={"store_id": workspace.store.store_id})
    return await _view(workspace)


@router.post("/online")
async def put_back(workspace: Workspace, user: CurrentUser, request: Request) -> ClosedView:
    """Shows the same version at the same address again."""
    _published(workspace)
    if "operator" in closed_for(workspace.record["store"]):
        why = (workspace.record["store"].get("blocked") or {}).get("reason", "not given")
        raise AppError(
            409,
            "blocked",
            f"This store is blocked. The reason: {why}",
            "Write to the people who run Store Builder if you do not agree.",
            work_saved=True,
        )
    if "unpaid" in closed_for(workspace.record["store"]):
        raise AppError(
            409,
            "unpaid",
            "Your plan has ended.",
            "Choose a plan under “Your account”. Your store comes back by itself then.",
            work_saved=True,
        )
    if "contact" in closed_for(workspace.record["store"]):
        need_contact(workspace.record["store"])
    leaving: LeavingData = request.app.state.leaving
    settings: Settings = request.app.state.settings
    share: Allowance | None = workspace.store.allowance
    if share and share.needs_plan:
        raise no_plan()
    try:
        opened = await leaving.lift(
            workspace.store.store_id,
            "owner",
            places=MOST_SHOPS if settings.deployment_provider == "server" else None,
            event=new_event("store.opened", user_id=user.id, reason="owner"),
            owned=(share.account_id, share.limits["online"]) if share else None,
        )
    except LimitReached as reached:
        raise limit_reached(reached) from None
    if not opened:
        raise AppError(
            409,
            "no_place",
            f"The server is full. {MOST_SHOPS} stores are online already.",
            "Your store is safe. Try again later.",
            work_saved=True,
        )
    return await _view(workspace)
