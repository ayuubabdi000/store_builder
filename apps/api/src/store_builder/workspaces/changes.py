"""Looking at a change to a store, and accepting or discarding it (FR-027, FR-029, FR-030)."""

import logging
from datetime import UTC, datetime
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter

from store_builder.agents.edit_steps import CHANGES
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.storefront_routes import approved_products
from store_builder.commerce.versions import VersionError, rebuild, version_record
from store_builder.core.database import (
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Record,
    StoreChange,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.jobs.queue import FAILURES, job_running, unfinished_job
from store_builder.workspaces.access import Workspace

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/changes", tags=["changes"])
MOST = 30


class Check(Strict):
    name: str
    passed: bool
    problems: list[str]


class ChangeView(Strict):
    id: UUID
    job_id: UUID
    request: str
    status: Literal[
        "generating",
        "checking",
        "ready",
        "accepted",
        "discarded",
        "failed",
        "refused",
        "no_change",
        "cancelled",
    ]
    outdated: bool  # the store changed since, so it can no longer be accepted
    summary: str  # what changed, or why nothing did
    notes: list[str]
    checks: list[Check]
    diff: str  # empty in the list of changes
    created_at: datetime


async def _views(store: StoreData, found: list[Record], *, diff: bool) -> list[ChangeView]:
    ids = [one["job_id"] for one in found]
    jobs = {job["_id"]: job for job in await store.find("jobs", {"_id": {"$in": ids}}, limit=MOST)}
    current = (await store.about()).get("current_version_id")
    views = []
    for one in found:
        status, summary = one["status"], one["summary"]
        job = jobs.get(one["job_id"], {})
        # A cancelled or abandoned job cannot write its own last word.
        if status in ("generating", "checking") and job.get("status") in ("failed", "cancelled"):
            status = job["status"]
        if status == "failed":
            code = job.get("error_code") or "unexpected"
            summary = FAILURES.get(code, FAILURES["unexpected"])[0]
        views.append(
            ChangeView(
                id=one["_id"],
                job_id=one["job_id"],
                request=one["request"],
                status=status,
                outdated=status == "ready" and one["base_version_id"] != current,
                summary=summary,
                notes=one["notes"],
                checks=[
                    Check(name=c["name"], passed=c["passed"], problems=c["problems"])
                    for c in one["check_results"]
                ],
                diff=one["diff"] if diff else "",
                created_at=one["created_at"],
            )
        )
    return views


async def _find(change_id: str, store: StoreData) -> Record:
    try:
        found = await store.find_one(CHANGES, {"_id": UUID(change_id)})
    except ValueError:
        found = None
    if found is None or found["base_version_id"] is None:  # a new store's first design
        raise not_found()
    return found


async def _one(store: StoreData, change_id: UUID) -> ChangeView:
    [view] = await _views(store, [await _find(str(change_id), store)], diff=True)
    return view


@router.get("")
async def recent(workspace: Workspace) -> list[ChangeView]:
    """Newest first, without the exact changes."""
    asked = {"base_version_id": {"$ne": None}}
    found = await workspace.store.find(CHANGES, asked, sort=[("created_at", -1)], limit=MOST)
    return await _views(workspace.store, found, diff=False)


@router.get("/{change_id}")
async def read(change_id: str, workspace: Workspace) -> ChangeView:
    return await _one(workspace.store, (await _find(change_id, workspace.store))["_id"])


def _undecidable(message: str, next_action: str) -> AppError:
    return AppError(409, "change_not_ready", message, next_action, work_saved=True)


async def _ready(change_id: str, store: StoreData) -> Record:
    change = await _find(change_id, store)
    if change["status"] == "accepted":
        raise _undecidable("You already accepted this change.", "Open your store.")
    if change["status"] == "discarded":
        raise _undecidable("You already discarded this change.", "Ask for it again.")
    # Only a change that passed every check ever becomes ready.
    if change["status"] != "ready" or not all(c["passed"] for c in change["check_results"]):
        raise _undecidable("This change did not pass its checks.", "Ask for another change.")
    return change


@router.post("/{change_id}/accept")
async def accept(change_id: str, workspace: Workspace, user: CurrentUser) -> ChangeView:
    """Makes the store's next version. Shoppers see it once the owner publishes it."""
    store = workspace.store
    change = await _ready(change_id, store)
    outdated = AppError(
        409,
        "change_outdated",
        "Your store changed since this was made.",
        "Ask for the change again.",
        work_saved=True,
    )
    if (await store.about()).get("current_version_id") != change["base_version_id"]:
        raise outdated
    if running := await unfinished_job(store):
        raise job_running(running)
    try:
        files = await rebuild(store, change["_id"])
    except VersionError as problem:
        logger.warning("change unusable", extra={"change_id": change["_id"], "why": str(problem)})
        raise outdated from problem
    newest = await store.find("store_versions", {}, sort=[("number", -1)], limit=1)
    version = version_record(
        uuid5(NAMESPACE_URL, f"{change['_id']}/version"),
        newest[0]["number"] + 1,
        change["storefront_commit"],
        change["config_id"],
        change["patch"],
        files,
        await approved_products(store),
        change["job_id"],
    )
    details = {"change": str(change["_id"]), "version": version["number"]}
    try:
        await store.save_together(
            StoreChange(
                {"current_version_id": version["_id"]},
                when={"current_version_id": change["base_version_id"]},
            ),
            Change(
                CHANGES,
                {"_id": change["_id"], "status": "ready"},
                {"$set": {"status": "accepted", "decided_at": datetime.now(UTC)}},
                required=True,
            ),
            Insert("store_versions", [version]),
            Insert(
                "events",
                [new_event("change.decided", user_id=user.id, decision="accepted", **details)],
            ),
        )
    except (ConditionFailed, DuplicateRecord):
        raise outdated from None
    return await _one(store, change["_id"])


@router.post("/{change_id}/discard")
async def discard(change_id: str, workspace: Workspace, user: CurrentUser) -> ChangeView:
    """The store stays exactly as it is."""
    store = workspace.store
    change = await _ready(change_id, store)
    event = new_event(
        "change.decided", user_id=user.id, decision="discarded", change=str(change["_id"])
    )
    decided = {"$set": {"status": "discarded", "decided_at": datetime.now(UTC)}}
    if (
        await store.update_one(
            CHANGES, {"_id": change["_id"], "status": "ready"}, decided, event=event
        )
        is None
    ):
        raise _undecidable("You already decided about this change.", "Refresh the page.")
    return await _one(store, change["_id"])
