"""What a kind of job must provide. The kinds that exist are listed in registry.py."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from store_builder.core.database import StoreData
from store_builder.jobs.queue import ClaimedJob


@dataclass(frozen=True)
class Waiting:
    """Returned by a job that needs the owner before it can go on."""

    question: str  # what the owner must do, such as "confirm_business"
    key: str = ""  # names this exact pause, so that a late answer cannot be used for another
    questions: list[str] = field(default_factory=list)  # shown to the owner to answer


@dataclass(frozen=True)
class JobKind:
    # Does the work. It may start again from the beginning after a restart, so saving must be
    # safe to repeat. Returns None when finished.
    run: Callable[[ClaimedJob], Awaitable[Waiting | None]]
    # Raises AppError if this store is not ready for the job.
    check: Callable[[StoreData], Awaitable[None]]
    # Increase when a waiting job from the old version could no longer continue.
    version: int = 1
    # Whether the owner may say what they want when starting it.
    takes_request: bool = False
    # Whether it makes no sense without one.
    needs_request: bool = False
    # How many pictures it would make now. The owner agrees to this number, and to its price.
    pictures: Callable[[StoreData], Awaitable[int]] | None = None
    # Whether the owner's page may start it directly. The others have their own route.
    startable: bool = True
