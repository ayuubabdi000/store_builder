"""Queues jobs and moves them through their states.

A worker holds a job through a claim that ends unless it is renewed. Every change that a worker
makes names its claim, so a worker that lost the job can no longer change it.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from store_builder.core.database import DuplicateRecord, JobQueueData, Record, StoreData
from store_builder.core.errors import AppError
from store_builder.core.events import EventType, new_event

UNFINISHED = ["queued", "running", "waiting_for_approval"]
MAX_CLAIMS = 3  # a job that keeps stopping its worker is given up after this many


class ClaimLost(Exception):
    """Another worker has this job now, so this one must stop."""


class JobFailed(Exception):
    """Raised by a job for a failure it expects. The code must be in FAILURES."""

    def __init__(self, code: str) -> None:
        if code not in FAILURES:
            raise ValueError(f"{code} has no message for the owner")
        super().__init__(code)
        self.code = code


# code: (what happened, what to do next). Only the code is stored.
FAILURES = {
    "unexpected": ("Something went wrong on our side.", "Try again in a moment."),
    "worker_stopped": ("This work kept stopping before it finished.", "Try again in a moment."),
    "workflow_changed": (
        "Store Builder was updated while this was waiting, so it could not continue.",
        "Start it again.",
    ),
}


async def enqueue(store: StoreData, kind: str, version: int, user_id: UUID) -> Record:
    """Adds a job, unless the store already has an unfinished one (FR-012)."""
    job: Record = {
        "_id": uuid4(),
        "kind": kind,
        "status": "queued",
        "workflow_version": version,
        "attempts": 0,
        "steps": [],
        "requested_by": user_id,
        "created_at": datetime.now(UTC),
    }
    event = new_event("job.queued", job_id=job["_id"], user_id=user_id, kind=kind)
    try:
        await store.insert("jobs", job, event=event)
    except DuplicateRecord:
        current = await store.find_one("jobs", {"status": {"$in": UNFINISHED}})
        raise AppError(
            409,
            "job_running",
            "Store Builder is already working on this store.",
            "Wait for the current work to finish, then try again.",
            work_saved=True,
            job_id=str(current["_id"]) if current else None,
        ) from None
    return job


async def resume(store: StoreData, job_id: UUID, user_id: UUID, answer: Record) -> Record:
    """Gives a waiting job the owner's answer and queues it again."""
    job = await store.update_one(
        "jobs",
        {"_id": job_id, "status": "waiting_for_approval"},
        {"$set": {"status": "queued", "waiting_for": None, "answer": answer, "attempts": 0}},
        event=new_event("job.resumed", job_id=job_id, user_id=user_id),
    )
    if job is None:
        raise AppError(
            409,
            "job_not_waiting",
            "This work is not waiting for an answer.",
            "Refresh the page to see where it is.",
            work_saved=True,
        )
    return job


class ClaimedJob:
    """One job held by this worker, with access to its store only."""

    def __init__(self, store: StoreData, record: Record, lease: timedelta) -> None:
        self.store = store
        self.id: UUID = record["_id"]
        self.kind: str = record["kind"]
        self.workflow_version: int = record.get("workflow_version", 0)
        self.requested_by: UUID | None = record.get("requested_by")
        self.answer: Record | None = record.get("answer")
        self.lease = lease
        self._claim_id: UUID = record["claim_id"]
        self._steps: list[Record] = list(record.get("steps", []))
        self._saving = asyncio.Lock()  # steps can run side by side

    @property
    def log_fields(self) -> dict[str, Any]:
        return {
            "job_id": self.id,
            "store_id": self.store.store_id,
            "user_id": self.requested_by,
            "kind": self.kind,
        }

    async def _change(self, fields: Record, event: Record | None = None) -> None:
        mine = {"_id": self.id, "status": "running", "claim_id": self._claim_id}
        if await self.store.update_one("jobs", mine, {"$set": fields}, event=event) is None:
            raise ClaimLost(str(self.id))

    def _event(self, event_type: EventType, /, **details: Any) -> Record:
        return new_event(event_type, job_id=self.id, user_id=self.requested_by, **details)

    async def renew(self) -> None:
        await self._change({"claimed_until": datetime.now(UTC) + self.lease})

    @asynccontextmanager
    async def step(self, name: str) -> AsyncIterator[None]:
        """Shows the owner what is happening. Its body may run again after a restart."""
        await self._mark(name, "running", "job.step_started")
        try:
            yield
        except ClaimLost:
            raise
        except Exception:
            await self._mark(name, "failed", "job.step_failed")
            raise
        await self._mark(name, "done", "job.step_finished")

    async def _mark(self, name: str, status: str, event: EventType) -> None:
        async with self._saving:
            now = datetime.now(UTC)
            old = next((s for s in self._steps if s["name"] == name), None)
            step = {**(old or {"name": name, "runs": 0}), "status": status}
            if status == "running":
                step.update(runs=step["runs"] + 1, started_at=now, finished_at=None)
            else:
                step["finished_at"] = now
            steps = [step if s["name"] == name else s for s in self._steps]
            if old is None:
                steps.append(step)
            await self._change({"steps": steps}, self._event(event, step=name, run=step["runs"]))
            self._steps = steps

    async def succeed(self) -> None:
        await self._finish("succeeded", None, self._event("job.succeeded"))

    async def fail(self, code: str) -> None:
        await self._finish("failed", code, self._event("job.failed", code=code))

    async def _finish(self, status: str, code: str | None, event: Record) -> None:
        fields = {"status": status, "error_code": code, "finished_at": datetime.now(UTC)}
        await self._change({**fields, "claim_id": None, "claimed_until": None}, event)

    async def wait_for(self, question: str) -> None:
        """Pauses until the owner answers. No worker is used in the meantime."""
        fields = {"status": "waiting_for_approval", "waiting_for": question, "answer": None}
        event = self._event("job.waiting", waiting_for=question)
        await self._change({**fields, "claim_id": None, "claimed_until": None}, event)

    async def release(self) -> None:
        """Gives the job back at once when this worker is told to stop."""
        fields = {"status": "queued", "claim_id": None, "claimed_until": None, "attempts": 0}
        await self._change(fields, self._event("job.released"))


async def claim_next(queue: JobQueueData, lease: timedelta) -> ClaimedJob | None:
    """Takes the oldest job that is queued, or whose worker stopped renewing its claim."""
    now = datetime.now(UTC)
    abandoned: Record = {"status": "running", "claimed_until": {"$lt": now}}
    while await queue.take_next(
        {**abandoned, "attempts": {"$gte": MAX_CLAIMS}},
        {
            "$set": {
                "status": "failed",
                "error_code": "worker_stopped",
                "finished_at": now,
                "claim_id": None,
                "claimed_until": None,
            }
        },
        lambda job: new_event(
            "job.failed", job_id=job["_id"], user_id=job.get("requested_by"), code="worker_stopped"
        ),
    ):
        pass
    taken = await queue.take_next(
        {"$or": [{"status": "queued"}, {**abandoned, "attempts": {"$lt": MAX_CLAIMS}}]},
        {
            "$set": {"status": "running", "claim_id": uuid4(), "claimed_until": now + lease},
            "$inc": {"attempts": 1},
        },
        lambda job: new_event(
            "job.claimed",
            job_id=job["_id"],
            user_id=job.get("requested_by"),
            attempt=job["attempts"],
        ),
    )
    return ClaimedJob(*taken, lease) if taken else None
