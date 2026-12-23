"""Starting jobs and reading their status (FR-011, FR-012)."""

import logging
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from store_builder.auth.routes import CurrentUser
from store_builder.core.database import Record
from store_builder.core.errors import AppError, ErrorBody, not_found
from store_builder.jobs.kinds import KINDS
from store_builder.jobs.queue import FAILURES, enqueue
from store_builder.workspaces.access import Workspace

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/jobs", tags=["jobs"])


class NewJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(max_length=40)


class StepView(BaseModel):
    name: str
    status: Literal["running", "done", "failed"]


class JobView(BaseModel):
    id: UUID
    kind: str
    status: Literal["queued", "running", "waiting_for_approval", "succeeded", "failed"]
    steps: list[StepView]
    waiting_for: str | None
    error: ErrorBody | None
    created_at: datetime
    finished_at: datetime | None


def _view(job: Record) -> JobView:
    error = None
    if job["status"] == "failed":
        code = job.get("error_code") or "unexpected"
        message, next_action = FAILURES.get(code, FAILURES["unexpected"])
        error = ErrorBody(
            code=code,
            message=message,
            next_action=next_action,
            work_saved=True,
            job_id=str(job["_id"]),
        )
    return JobView(
        id=job["_id"],
        kind=job["kind"],
        status=job["status"],
        steps=[
            # A step cannot still be running once its job has failed.
            StepView(
                name=s["name"],
                status="failed" if error and s["status"] == "running" else s["status"],
            )
            for s in job.get("steps", [])
        ],
        waiting_for=job.get("waiting_for"),
        error=error,
        created_at=job["created_at"],
        finished_at=job.get("finished_at"),
    )


@router.post("", status_code=202)
async def start(body: NewJob, workspace: Workspace, user: CurrentUser) -> JobView:
    kind = KINDS.get(body.kind)
    if kind is None:
        raise AppError(
            422, "unknown_job", "Store Builder cannot do that yet.", "Choose something else."
        )
    await kind.check(workspace.store)
    job = await enqueue(workspace.store, body.kind, kind.version, user.id)
    logger.info(
        "job queued",
        extra={"job_id": job["_id"], "store_id": workspace.store.store_id, "user_id": user.id},
    )
    return _view(job)


@router.get("")
async def recent(workspace: Workspace) -> list[JobView]:
    """The latest jobs, newest first."""
    jobs = await workspace.store.find("jobs", {}, sort=[("created_at", -1), ("_id", 1)], limit=20)
    return [_view(job) for job in jobs]


@router.get("/{job_id}")
async def read(job_id: str, workspace: Workspace) -> JobView:
    try:
        job = await workspace.store.find_one("jobs", {"_id": UUID(job_id)})
    except ValueError:
        job = None
    if job is None:
        raise not_found()
    return _view(job)
