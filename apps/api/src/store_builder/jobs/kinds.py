"""The kinds of job that exist. Each feature adds its own here."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from store_builder.core.database import StoreData
from store_builder.jobs.queue import ClaimedJob


@dataclass(frozen=True)
class Waiting:
    """Returned by a job that needs the owner before it can go on."""

    question: str


@dataclass(frozen=True)
class JobKind:
    # Does the work. It may start again from the beginning after a restart, so saving must be
    # safe to repeat. Returns None when finished.
    run: Callable[[ClaimedJob], Awaitable[Waiting | None]]
    # Raises AppError if this store is not ready for the job.
    check: Callable[[StoreData], Awaitable[None]]
    # Increase when a waiting job from the old version could no longer continue.
    version: int = 1


KINDS: dict[str, JobKind] = {}
