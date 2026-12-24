"""What a hosting service must be able to do. The rest of Store Builder knows nothing else of it."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID


class PublishUnavailable(Exception):
    """No clear answer. What was asked for may or may not have happened."""


class PublishRefused(Exception):
    """A clear no. The code is one of FAILURES in jobs/queue.py."""

    def __init__(self, code: str, reason: str = "") -> None:
        super().__init__(reason or code)
        self.code = code


@dataclass(frozen=True)
class Release:
    """One version of one store, ready to be built by the hosting service."""

    deployment_id: UUID
    project: str  # each store has its own
    files: Mapping[str, bytes]
    settings: Mapping[str, str]  # public values that the running store reads. Never a secret.


@dataclass(frozen=True)
class Built:
    id: str
    address: str  # its own address, which nobody is told. Shoppers use the public one.
    state: Literal["building", "ready", "failed"]
    reason: str = ""


class Publisher(Protocol):
    @property
    def name(self) -> str: ...

    async def find(self, project: str, deployment_id: UUID) -> Built | None:
        """What an earlier `create` made, even if its answer was lost."""

    async def create(self, release: Release) -> Built:
        """Starts a build that shoppers cannot see."""

    async def read(self, built_id: str) -> Built: ...

    async def make_live(self, built_id: str, name: str) -> str:
        """Moves the public address to this build, and returns it. Safe to repeat."""

    async def visit(self, address: str, path: str) -> tuple[int, str]:
        """Opens a page as a shopper would, without any key."""
