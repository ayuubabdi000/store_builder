"""Deleting a store or an account, with time to change one's mind (FR-309, FR-310)."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.accounts.password import Password, confirm_password
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.commerce.brand import latest_brand
from store_builder.core.database import DuplicateRecord, LeavingData, StoreData
from store_builder.core.errors import AppError
from store_builder.core.events import new_event
from store_builder.jobs.queue import cancel, unfinished_job
from store_builder.mail.messages import tell
from store_builder.workspaces.access import LeavingWorkspace, OwnedWorkspace, being_deleted
from store_builder.workspaces.text import clean_line

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/deletion", tags=["deleting"])
# As long as backups are kept, so nearly every backup that exists already holds the request.
TIME_TO_THINK = timedelta(days=14)
PAUSE = 60 * 60.0  # seconds
SOON = 30.0  # seconds, for what is due. Somebody waits for it (013, FR-1216).


class DeletionView(Strict):
    delete_at: datetime | None


class DeleteStore(Password):
    name: str = Field(max_length=200)


def _same(one: str, other: str) -> bool:
    return clean_line(one).casefold() == clean_line(other).casefold()


async def need_name(workspace: OwnedWorkspace, typed: str) -> None:
    brand = await latest_brand(workspace.store)
    # The menu shows the name of the brand, and the list of stores the first name.
    names = [workspace.record["name"], *([brand["name"]] if brand else [])]
    if not any(_same(typed, name) for name in names):
        raise AppError(
            422,
            "wrong_name",
            "That is not the name of this store.",
            "Type the name as it is written above.",
        )


async def stop_work(store: StoreData, user_id: UUID) -> None:
    if job := await unfinished_job(store):
        await cancel(store, job["_id"], user_id)


@router.post("")
async def ask(
    body: DeleteStore,
    workspace: LeavingWorkspace,
    user: CurrentUser,
    accounts: Accounts,
    request: Request,
) -> DeletionView:
    await need_name(workspace, body.name)
    await confirm_password(accounts, user, body.password)
    leaving: LeavingData = request.app.state.leaving
    if await leaving.waiting(workspace.store.store_id):
        raise being_deleted()
    await stop_work(workspace.store, user.id)
    due = await _request(leaving, "store", workspace.store.store_id)
    event = new_event("deletion.requested", user_id=user.id)
    await workspace.store.insert("events", event)
    await tell(request, "deletion_started", user.email, user.id)
    logger.info("deletion requested", extra={"store_id": workspace.store.store_id})
    return DeletionView(delete_at=due)


@router.delete("")
async def keep(workspace: LeavingWorkspace, user: CurrentUser, request: Request) -> DeletionView:
    """The store stays offline until its owner puts it back."""
    leaving: LeavingData = request.app.state.leaving
    if await leaving.waiting(workspace.store.store_id):
        await change_mind(leaving, workspace.store.store_id)
        event = new_event("deletion.withdrawn", user_id=user.id)
        await workspace.store.insert("events", event)
        await tell(request, "deletion_withdrawn", user.email, user.id)
    return DeletionView(delete_at=await leaving.waiting(user.id))


async def change_mind(leaving: LeavingData, subject_id: UUID) -> None:
    if not await leaving.withdraw(subject_id) and await leaving.waiting(subject_id):
        raise AppError(
            409,
            "too_late",
            "The 14 days are over, and this is being deleted right now.",
            "It can no longer be stopped.",
        )


async def delete_account(leaving: LeavingData, user_id: UUID) -> datetime:
    if await leaving.waiting(user_id):
        raise being_deleted()
    for store in await leaving.stores_of(user_id):
        await stop_work(store, user_id)
    due = await _request(leaving, "account", user_id)
    logger.info("deletion requested", extra={"user_id": user_id})
    return due


async def _request(
    leaving: LeavingData, kind: Literal["store", "account"], subject_id: UUID
) -> datetime:
    now = datetime.now(UTC)
    due = now + TIME_TO_THINK
    try:
        await leaving.request(kind, subject_id, now, due)
    except DuplicateRecord:
        raise being_deleted() from None
    return due


async def delete_what_is_due(leaving: LeavingData, pause: float = SOON) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            if done := await leaving.delete_due(datetime.now(UTC)):
                logger.info("deleted for good", extra={"entries": done})
        except Exception:  # tried again a moment later
            logger.exception("could not look for what must be deleted")
        await asyncio.sleep(pause)


async def end_what_is_old(leaving: LeavingData, pause: float = PAUSE) -> None:
    """The same, for what has time."""
    while True:
        try:
            if fakes := await leaving.delete_fakes(datetime.now(UTC)):
                logger.info("accounts deleted that nobody confirmed", extra={"accounts": fakes})
            if closed := await leaving.close_without_contact(datetime.now(UTC)):
                logger.info("stores without a contact closed", extra={"stores": closed})
        except Exception:  # tried again an hour later
            logger.exception("could not look for what is old")
        await asyncio.sleep(pause)
