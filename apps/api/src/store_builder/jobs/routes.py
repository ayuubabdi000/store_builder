"""Starting jobs and reading their status (FR-011, FR-012)."""

import logging
from dataclasses import replace
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from store_builder.auth.routes import CurrentUser
from store_builder.core.database import Record
from store_builder.core.errors import AppError, ErrorBody, not_found
from store_builder.jobs.queue import FAILURES, cancel, enqueue, resume
from store_builder.jobs.registry import KINDS
from store_builder.models_gateway.stand_in import NAME as STAND_IN
from store_builder.usage.limits import NEEDS
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.briefs import Text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/jobs", tags=["jobs"])


# Only for failures that come from the request, after the first ones of a month (FR-704 of 008).
CHARGED = " It was charged, because too many requests of this month did not work."


class NewJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(max_length=40)
    request: Annotated[Text, Field(max_length=500)] = ""  # what to change, for some kinds


class Answers(BaseModel):
    """One answer to each question, in order. An empty answer means "decide for me"."""

    model_config = ConfigDict(extra="forbid")

    answers: list[Annotated[Text, Field(max_length=300)]] = Field(max_length=10)


class StepView(BaseModel):
    name: str
    status: Literal["running", "done", "failed"]


class JobView(BaseModel):
    id: UUID
    kind: str
    status: Literal["queued", "running", "waiting_for_approval", "succeeded", "failed", "cancelled"]
    steps: list[StepView]
    waiting_for: str | None
    questions: list[str]
    is_example: bool  # the stand-in is used, not AI
    error: ErrorBody | None
    created_at: datetime
    finished_at: datetime | None


def _view(job: Record) -> JobView:
    error = None
    if job["status"] == "failed":
        code = job.get("error_code") or "unexpected"
        message, next_action = FAILURES.get(code, FAILURES["unexpected"])
        held = job.get("reserved", {})
        if held.get("credits") and job.get("settled"):
            next_action += CHARGED if held["purses"] else " Your credits are back."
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
        questions=job.get("questions", []),
        is_example=job.get("usage", {}).get("model") == STAND_IN,
        error=error,
        created_at=job["created_at"],
        finished_at=job.get("finished_at"),
    )


@router.post("", status_code=202)
async def start(body: NewJob, workspace: Workspace, user: CurrentUser, request: Request) -> JobView:
    kind = KINDS.get(body.kind)
    if kind is None or not kind.startable:
        raise AppError(
            422, "unknown_job", "Store Builder cannot do that yet.", "Choose something else."
        )
    if body.request and not kind.takes_request:
        raise AppError(
            422, "request_not_used", "This work takes no instructions.", "Start it without them."
        )
    if kind.needs_request and not body.request:
        raise AppError(
            422, "request_missing", "Say what you want to change first.", "Describe one change."
        )
    await kind.check(workspace.store)
    needs = None
    if kind.pictures and request.app.state.settings.image_model_provider != "off":
        needs = replace(NEEDS[body.kind], pictures=await kind.pictures(workspace.store))
    job = await enqueue(
        workspace.store, body.kind, kind.version, user.id, body.request or None, needs=needs
    )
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


async def _find(job_id: str, workspace: Workspace) -> Record:
    try:
        job = await workspace.store.find_one("jobs", {"_id": UUID(job_id)})
    except ValueError:
        job = None
    if job is None:
        raise not_found()
    return job


@router.get("/{job_id}")
async def read(job_id: str, workspace: Workspace) -> JobView:
    return _view(await _find(job_id, workspace))


@router.post("/{job_id}/cancel")
async def stop(job_id: str, workspace: Workspace, user: CurrentUser) -> JobView:
    job = await _find(job_id, workspace)
    return _view(await cancel(workspace.store, job["_id"], user.id))


@router.post("/{job_id}/answers")
async def answer(job_id: str, body: Answers, workspace: Workspace, user: CurrentUser) -> JobView:
    job = await _find(job_id, workspace)
    asked = len(job.get("questions", []))
    if job.get("waiting_for") == "answer_questions" and len(body.answers) != asked:
        raise AppError(
            422,
            "answers_missing",
            "Each question needs an answer.",
            "Answer the questions, or leave one empty to let Store Builder decide.",
            work_saved=True,
        )
    reply = {"answers": body.answers}
    return _view(await resume(workspace.store, job["_id"], user.id, "answer_questions", reply))
