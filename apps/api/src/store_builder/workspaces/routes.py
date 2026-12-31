"""Workspace routes."""

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.core.database import LeavingData
from store_builder.core.errors import AppError
from store_builder.workspaces import service
from store_builder.workspaces.access import Workspace, allowance, being_deleted
from store_builder.workspaces.service import WorkspaceListItem, WorkspaceView
from store_builder.workspaces.text import clean_line

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces", tags=["workspaces"])


class NewWorkspace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str,
        BeforeValidator(lambda value: clean_line(value) if isinstance(value, str) else value),
        Field(min_length=1, max_length=80),
    ] = service.NO_NAME
    way: Literal["own", "idea"] = "idea"  # whether this owner sells already (012)


@router.get("")
async def list_mine(user: CurrentUser, accounts: Accounts) -> list[WorkspaceListItem]:
    return await service.list_workspaces(accounts, user.id)


@router.post("", status_code=201)
async def create(
    body: NewWorkspace, user: CurrentUser, accounts: Accounts, request: Request
) -> WorkspaceView:
    if (await accounts.about_user(user.id) or {}).get("helper_only"):
        raise AppError(
            403,
            "helper_only",
            "Your account is only for helping.",
            "For a store of your own, ask the person who runs Store Builder.",
        )
    leaving: LeavingData = request.app.state.leaving
    if await leaving.waiting(user.id):
        raise being_deleted()
    workspace = await service.create_workspace(
        accounts, user.id, body.name, await allowance(request, user), body.way
    )
    logger.info("workspace created", extra={"user_id": user.id, "workspace_id": workspace.id})
    return workspace


@router.get("/{workspace_id}")
async def open_one(workspace: Workspace) -> WorkspaceView:
    return service.view(workspace.record)
