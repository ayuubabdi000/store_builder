"""Reading, correcting, and confirming the business specification, or "business plan" (FR-006)."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import ConfigDict, Field

from store_builder.agents.business import details_of, plan_problems
from store_builder.agents.schemas import BusinessSpec, Category, Identity, Phrase, Strict
from store_builder.auth.routes import CurrentUser
from store_builder.core.database import DuplicateRecord, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.jobs.queue import job_running, resume, unfinished_job
from store_builder.models_gateway.stand_in import NAME as STAND_IN
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.briefs import Text

router = APIRouter(prefix="/workspaces/{workspace_id}/brief/summary", tags=["business plan"])
PAUSE = "confirm_business"


class SummaryView(BusinessSpec):
    model_config = ConfigDict(extra="ignore")

    revision: int
    is_example: bool  # written by the stand-in, not by AI
    kept: list[str]  # what the owner has changed. Everything else is a suggestion.
    confirmed_at: datetime | None


class Corrections(Strict):
    """Everything an owner may change. The rest comes from the brief or from fixed rules."""

    revision: int  # the one on screen, so that a newer plan is never overwritten
    identity: Identity
    delivery_area: Phrase
    quantity_limit: int | None = Field(None, ge=1, le=100_000)
    categories: list[Category] = Field(min_length=1, max_length=6)


class Confirmation(Strict):
    revision: int


class ChangeRequest(Strict):
    revision: int
    request: Annotated[Text, Field(min_length=3, max_length=500)]


def _view(brief: Record) -> SummaryView:
    summary = brief["summary"]
    return SummaryView(
        **{name: summary[name] for name in BusinessSpec.model_fields},
        revision=summary["revision"],
        is_example=summary["model"] == STAND_IN,
        kept=sorted(brief.get("kept") or {}),
        confirmed_at=brief.get("summary_confirmed_at"),
    )


def _changed() -> AppError:
    return AppError(
        409,
        "plan_changed",
        "The plan changed since you opened it.",
        "Refresh the page and check it again.",
        work_saved=True,
    )


async def _current(store: StoreData, revision: int) -> tuple[Record, UUID | None]:
    """The brief with this exact plan, and the job that waits for it to be confirmed, if any."""
    job = await unfinished_job(store)
    if job and job.get("waiting_for") != PAUSE:
        raise job_running(job)
    brief = await store.find_one("briefs", {})
    if brief is None or not brief.get("summary"):
        raise not_found()
    if brief["summary"]["revision"] != revision:
        raise _changed()
    return brief, job["_id"] if job else None


@router.get("")
async def read(workspace: Workspace) -> SummaryView | None:
    brief = await workspace.store.find_one("briefs", {})
    return _view(brief) if brief and brief.get("summary") else None


@router.put("")
async def correct(body: Corrections, workspace: Workspace) -> SummaryView:
    brief, _ = await _current(workspace.store, body.revision)
    problems = plan_problems(body.categories)
    if problems:
        raise AppError(
            422,
            "plan_invalid",
            "The plan needs fixing.",
            "Correct the marked parts and save again.",
            fields={key.removeprefix("plan."): text for key, text in problems.items()},
        )
    old = brief["summary"]
    categories = [category.model_dump() for category in body.categories]
    summary = {
        **old,
        "id": uuid4(),  # a corrected plan is a new version, so it needs a new approval
        "revision": body.revision + 1,
        # The owner's name for the business is changed in the brief.
        "identity": {**body.identity.model_dump(), "given_name": old["identity"]["given_name"]},
        "plan": {**old["plan"], "quantity_limit": body.quantity_limit, "categories": categories},
        "commerce": {**old["commerce"], "delivery_area": body.delivery_area},
    }
    before, now = details_of(old), details_of(summary)
    changed = {name: value for name, value in now.items() if value != before[name]}
    kept = {**(brief.get("kept") or {}), **changed}
    saved = await workspace.store.update_one(
        "briefs",
        {"summary.id": old["id"]},
        {"$set": {"summary": summary, "summary_confirmed_at": None, "kept": kept}},
    )
    if saved is None:
        raise _changed()
    return _view(saved)


@router.post("/confirm")
async def confirm(body: Confirmation, workspace: Workspace, user: CurrentUser) -> SummaryView:
    """Records the approval, then lets a waiting job go on. Each part is safe to repeat."""
    store = workspace.store
    brief, job_id = await _current(store, body.revision)
    subject = brief["summary"]["id"]
    now = datetime.now(UTC)
    approval = {
        "_id": uuid4(),
        "user_id": user.id,
        "subject_type": "business_spec",
        "subject_id": subject,
        "decision": "approved",
        "created_at": now,
    }
    event = new_event(
        "approval.recorded",
        job_id=job_id,
        user_id=user.id,
        subject_type="business_spec",
        subject_id=subject,
    )
    try:
        await store.insert("approvals", approval, event=event)
    except DuplicateRecord:
        pass  # approved by an earlier click
    if not brief.get("summary_confirmed_at"):
        confirmed = await store.update_one(
            "briefs", {"summary.id": subject}, {"$set": {"summary_confirmed_at": now}}
        )
        if confirmed is None:
            raise _changed()
        brief = confirmed
    if job_id:
        await resume(store, job_id, user.id, PAUSE, {})
    return _view(brief)


@router.post("/change", status_code=202)
async def ask_for_change(body: ChangeRequest, workspace: Workspace, user: CurrentUser) -> None:
    """Sends the plan back to the Business Agent with the owner's words."""
    _, job_id = await _current(workspace.store, body.revision)
    if job_id is None:
        raise AppError(
            409,
            "job_not_waiting",
            "This plan can no longer be changed by AI.",
            "Edit it yourself, or make a new plan.",
            work_saved=True,
        )
    await resume(workspace.store, job_id, user.id, PAUSE, {"change": body.request})
