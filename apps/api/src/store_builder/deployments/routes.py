"""Approving a version for publishing, and what became of it (FR-032 to FR-034)."""

import logging
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request

from store_builder.accounts.plans import state_of
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.core.config import Settings
from store_builder.core.database import CreditData, NoRoom, PlaceData, PlanData
from store_builder.core.errors import AppError, not_found
from store_builder.deployments.providers import api_address
from store_builder.deployments.service import (
    DEPLOYMENTS,
    approve_and_queue,
    not_checked,
    passed_checks,
)
from store_builder.jobs.queue import FAILURES
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.trust.checking import need_allowed_store
from store_builder.trust.contact import write_contact
from store_builder.workspaces.access import Workspace, closed_for

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["publishing"])
MOST = 50
UNFINISHED = ("queued", "building", "status_unknown", "verifying")


class VersionView(Strict):
    id: UUID
    number: int
    created_at: datetime
    products: int  # how many it was checked with
    checks: list[str]  # the ones that it passed, or empty if it cannot be published


class DeploymentView(Strict):
    id: UUID
    version: int
    status: Literal[
        "queued",
        "building",
        "status_unknown",
        "verifying",
        "live",
        "replaced",
        "failed",
        "cancelled",
    ]
    problem: str | None
    created_at: datetime


class DeploymentsView(Strict):
    available: bool  # a hosting service is connected
    is_example: bool  # nothing really goes online
    url: str | None  # where shoppers find the store now
    live_version: int | None
    deployments: list[DeploymentView]  # newest first
    closed_for: list[str]  # why shoppers cannot open it now
    delete_at: datetime | None
    blocked: str | None  # why the operator closed it
    waits: bool = False  # goes online by itself as soon as there is a place
    server_lost: bool = False  # it is closed until its server is back, or another one has room


class Started(Strict):
    job_id: UUID


@router.get("/versions")
async def versions(workspace: Workspace) -> list[VersionView]:
    """Newest first."""
    store = workspace.store
    found = await store.find("store_versions", {}, sort=[("number", -1)], limit=MOST)
    return [
        VersionView(
            id=version["_id"],
            number=version["number"],
            created_at=version["created_at"],
            products=len(version["catalog_snapshot"]),
            checks=await passed_checks(store, version),
        )
        for version in found
    ]


@router.post("/versions/{version_id}/deploy", status_code=202)
async def deploy(
    version_id: str,
    workspace: Workspace,
    user: CurrentUser,
    accounts: Accounts,
    request: Request,
) -> Started:
    """Calling this is the owner's approval of exactly this version."""
    try:
        wanted = UUID(version_id)
    except ValueError:
        raise not_found() from None
    settings: Settings = request.app.state.settings
    if settings.deployment_provider == "off":
        raise AppError(
            409,
            "publishing_off",
            "Publishing is not connected yet.",
            "Your store is safe. You can publish it once a hosting service is connected.",
            work_saved=True,
        )
    # From the day of credits, publishing needs a paid plan instead (009, FR-808).
    credits: CreditData = request.app.state.credits
    paid = await credits.prices(datetime.now(UTC)) is not None
    if not paid and "confirmed_at" not in (await accounts.about_user(user.id) or {}):
        raise AppError(
            409,
            "not_confirmed",
            "Confirm your email address first.",
            "Open the link in our message, or ask for a new one under “Your account”.",
            work_saved=True,
        )
    await need_allowed_store(workspace.store)
    provider, store_id = settings.deployment_provider, workspace.store.store_id
    places: PlaceData = request.app.state.places
    had = await places.of(store_id)
    if provider == "server":
        try:
            await places.take(store_id, MOST_SHOPS, datetime.now(UTC), kept=True)
        except NoRoom:
            if settings.hosting_provider == "off":
                message, next_action = FAILURES["server_full"]
                raise AppError(409, "server_full", message, next_action, work_saved=True) from None
            await write_contact(workspace, accounts, user, request)
            await _wait(workspace, wanted, user.id, request)
            raise AppError(
                409,
                "waiting_for_server",
                "All places are taken, so your store waits for one.",
                "It goes online by itself as soon as there is a place. You do not have to do "
                "anything.",
                work_saved=True,
            ) from None
    try:
        await write_contact(workspace, accounts, user, request)
        job = await approve_and_queue(
            workspace.store, wanted, user.id, provider, api_address(settings)
        )
    except Exception:
        if had is None:  # not the place of a version that is on its way already
            await places.free(store_id, only_kept=True)
        raise
    logger.info(
        "publishing approved",
        extra={"job_id": job["_id"], "store_id": workspace.store.store_id, "user_id": user.id},
    )
    return Started(job_id=job["_id"])


async def _wait(workspace: Workspace, version_id: UUID, user_id: UUID, request: Request) -> None:
    """Only what could be published now, and only for owners who have paid for a place."""
    store = workspace.store
    version = await store.find_one("store_versions", {"_id": version_id})
    if version is None:
        raise not_found()
    if not await passed_checks(store, version):
        raise not_checked()
    plans: PlanData = request.app.state.plans
    now = datetime.now(UTC)
    if state_of(await plans.of(user_id), now) not in ("runs", "late"):
        raise AppError(
            409,
            "no_room",
            "All places are taken, so your store cannot go online now.",
            "Under “Your plan” you see what is possible. Your store is safe.",
            work_saved=True,
        )
    await request.app.state.places.wait_to_publish(user_id, store.store_id, version_id, now)


@router.delete("/deployments/waiting")
async def do_not_publish(
    workspace: Workspace, user: CurrentUser, request: Request
) -> DeploymentsView:
    """The store does not go online by itself any more. Its owner stays in line for a place."""
    await request.app.state.places.do_not_publish(user.id, workspace.store.store_id)
    return await deployments(workspace, request)


@router.get("/deployments")
async def deployments(workspace: Workspace, request: Request) -> DeploymentsView:
    store = workspace.store
    found = await store.find(DEPLOYMENTS, {}, sort=[("created_at", -1), ("_id", 1)], limit=MOST)
    numbers = {
        version["_id"]: version["number"]
        for version in await store.find("store_versions", {}, limit=1000)
    }
    jobs = {
        job["_id"]: job
        for job in await store.find(
            "jobs", {"_id": {"$in": [one["job_id"] for one in found]}}, limit=MOST
        )
    }
    views = []
    for one in found:
        status, code = one["status"], one["error_code"]
        job = jobs.get(one["job_id"], {})
        # A cancelled or abandoned job cannot write its own last word.
        if status in UNFINISHED and job.get("status") in ("failed", "cancelled"):
            status, code = job["status"], job.get("error_code")
        views.append(
            DeploymentView(
                id=one["_id"],
                version=numbers[one["version_id"]],
                status=status,
                problem=FAILURES.get(code, FAILURES["unexpected"])[0] if code else None,
                created_at=one["created_at"],
            )
        )
    live = next((one for one in found if one["status"] == "live"), None)
    live = live or await store.find_one(DEPLOYMENTS, {"status": "live"})
    settings: Settings = request.app.state.settings
    return DeploymentsView(
        available=settings.deployment_provider != "off",
        is_example=(live["provider"] if live else settings.deployment_provider) == "fake",
        url=live["url"] if live else None,
        live_version=numbers[live["version_id"]] if live else None,
        deployments=views,
        closed_for=closed_for(workspace.record["store"]),
        delete_at=workspace.record.get("delete_at"),
        blocked=(workspace.record["store"].get("blocked") or {}).get("reason"),
        waits=await request.app.state.places.waits_for(store.store_id),
        server_lost=await request.app.state.places.server_is_lost(store.store_id),
    )
