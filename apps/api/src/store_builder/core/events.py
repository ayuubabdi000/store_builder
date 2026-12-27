"""The add-only history of what happened in a store (NFR-006)."""

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from store_builder.core.database import Record, StoreData
from store_builder.core.logging import redact

EventType = Literal[
    "job.queued",
    "job.claimed",
    "job.step_started",
    "job.step_finished",
    "job.step_failed",
    "job.waiting",
    "job.resumed",
    "job.released",
    "job.succeeded",
    "job.failed",
    "job.cancelled",
    "agent.attempt",
    "agent.handoff",
    "approval.recorded",
    "tool.denied",
    "store.checked",
    "store.created",
    "change.decided",
    "deployment.started",
    "deployment.finished",
    "store.closed",
    "store.opened",
    "deletion.requested",
    "deletion.withdrawn",
    "shopper.forgotten",
    "order.changed",
    "stock.changed",
    "customer.forgotten",
    "selling.changed",
    "real.asked",
    "real.decided",
    "order.step",
    "order.request",
]


def new_event(
    event_type: EventType,
    /,
    *,
    job_id: UUID | None = None,
    user_id: UUID | None = None,
    **details: Any,
) -> Record:
    """Builds an event. Pass it to a StoreData change so that both are saved together."""
    return {
        "_id": uuid4(),
        "type": event_type,
        "job_id": job_id,
        "user_id": user_id,
        "details": redact(details),
        "created_at": datetime.now(UTC),
    }


async def record_event(store: StoreData, event: Record) -> None:
    """For something that changes no other record, such as a denied tool."""
    await store.insert("events", event)


async def job_history(store: StoreData, job_id: UUID, *, limit: int = 1000) -> list[Record]:
    """Everything recorded about one job, oldest first."""
    return await store.find(
        "events", {"job_id": job_id}, sort=[("created_at", 1), ("_id", 1)], limit=limit
    )
