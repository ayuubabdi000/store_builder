"""Saving, checking, and submitting a business brief (FR-004, FR-005)."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.jobs.queue import job_running, unfinished_job
from store_builder.trust.checking import need_allowed_brief
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.text import clean_line, clean_text

router = APIRouter(prefix="/workspaces/{workspace_id}/brief", tags=["brief"])

Line = Annotated[str, BeforeValidator(lambda v: clean_line(v) if isinstance(v, str) else v)]
Text = Annotated[str, BeforeValidator(lambda v: clean_text(v) if isinstance(v, str) else v)]
# All use two decimal places. Others need different price handling.
Currency = Literal["USD", "EUR", "GBP", "CAD", "AUD", "INR", "AED", "KES", "NGN", "ZAR"]

SHORTEST_DESCRIPTION = 20


HOME = "Somalia"  # unless the owner names another country (009, FR-803)


class BriefContent(BaseModel):
    """A draft may be incomplete, so only the longest lengths are checked while saving."""

    model_config = ConfigDict(extra="forbid")

    description: Text = Field("", max_length=2000)
    category: Line = Field("", max_length=60)
    target_customers: Text = Field("", max_length=300)
    business_name: Line = Field("", max_length=80)
    style: Text = Field("", max_length=300)
    currency: Currency = "USD"
    country: Annotated[Line, Field(min_length=1, max_length=60)] = HOME


class BriefView(BriefContent):
    updated_at: datetime
    submitted_at: datetime | None


def _view(record: Record) -> BriefView:
    names = [*BriefContent.model_fields, "updated_at"]
    content = {name: record[name] for name in names if record.get(name) is not None}
    return BriefView(**content, submitted_at=record.get("submitted_at"))


async def _load(store: StoreData) -> BriefView:
    record = await store.find_one("briefs", {})
    if record is None:
        raise not_found()
    return _view(record)


def find_problems(brief: BriefContent) -> dict[str, str]:
    problems = {}
    if not brief.description:
        problems["description"] = "Describe your business."
    elif len(brief.description) < SHORTEST_DESCRIPTION:
        problems["description"] = f"Write at least {SHORTEST_DESCRIPTION} characters."
    return problems


@router.get("")
async def read(workspace: Workspace) -> BriefView:
    return await _load(workspace.store)


@router.put("")
async def save(body: BriefContent, workspace: Workspace) -> BriefView:
    current = await _load(workspace.store)
    if body == BriefContent(**current.model_dump(include=set(BriefContent.model_fields))):
        return current
    # Changing the brief now would pull it out from under the work that is using it.
    if job := await unfinished_job(workspace.store):
        raise job_running(job)
    if body.currency != current.currency and await workspace.store.find_one(
        "products", {"status": "approved"}
    ):
        raise AppError(
            409,
            "currency_fixed",
            "The currency cannot change once products are approved.",
            f"Keep {current.currency}, or remove your products first.",
            work_saved=True,
        )
    # Another description is another business. Then nothing that was changed in the old plan counts.
    anew: Record = {"kept": {}} if body.description != current.description else {}
    # A changed brief must be submitted again, and any summary of the old text no longer applies.
    record = await workspace.store.update_one(
        "briefs",
        {},
        {
            "$set": {
                **body.model_dump(),
                **anew,
                "updated_at": datetime.now(UTC),
                "submitted_at": None,
                "summary": None,
                "summary_confirmed_at": None,
            }
        },
    )
    if record is None:
        raise not_found()
    return _view(record)


@router.post("/submit")
async def submit(workspace: Workspace) -> BriefView:
    current = await _load(workspace.store)
    problems = find_problems(current)
    if problems:
        raise AppError(
            422,
            "brief_incomplete",
            "Your brief needs a little more.",
            "Complete the marked fields and submit again.",
            work_saved=True,
            fields=problems,
        )
    if current.submitted_at:
        return current
    await need_allowed_brief(workspace.store, current.model_dump())
    # Matching updated_at makes sure that what is submitted is exactly what was checked.
    record = await workspace.store.update_one(
        "briefs",
        {"updated_at": current.updated_at},
        {"$set": {"submitted_at": datetime.now(UTC)}},
    )
    if record is None:
        raise AppError(
            409,
            "brief_changed",
            "Your brief changed while it was being submitted.",
            "Check it and submit again.",
            work_saved=True,
        )
    return _view(record)
