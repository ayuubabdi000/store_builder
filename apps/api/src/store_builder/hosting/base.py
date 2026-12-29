"""What Store Builder needs of a hosting provider, whichever it is (010).

Adapters make one attempt and never repeat it, because the caller decides about that.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol


class ProviderAway(Exception):
    """Nothing was done, and it may work later. `after` is how many seconds to wait."""

    def __init__(self, reason: str, after: float = 0) -> None:
        super().__init__(reason)
        self.after = after


class ProviderRefused(Exception):
    """A clear no. It does not work before somebody changes something."""


class Unclear(Exception):
    """Perhaps money was spent. Look it up, and never send it again."""


@dataclass(frozen=True)
class Offer:
    item_id: str
    name: str
    price: int  # of each later period, in cents without taxes
    first_price: int
    months: int
    memory_mb: int | None  # None if the provider does not say
    disk_mb: int | None
    cpus: int | None


@dataclass(frozen=True)
class Machine:
    id: int
    subscription_id: str | None
    data_center_id: int | None
    hostname: str
    state: str
    address: str | None
    memory_mb: int
    disk_mb: int
    cpus: int


@dataclass(frozen=True)
class Subscription:
    id: str
    status: str
    renews_itself: bool
    ends: datetime | None
    renewal_price: int
    currency: str


@dataclass(frozen=True)
class Purchase:
    item_id: str
    template_id: int
    data_center_id: int
    hostname: str
    script_id: int


@dataclass(frozen=True)
class Done:
    state: Literal["done", "paying"]
    order_id: int
    subscription_id: str | None = None
    total: int | None = None  # cents with taxes
    machine: Machine | None = None


class HostingProvider(Protocol):
    """Everything that may be asked. Nothing in here deletes, stops, or recreates a server."""

    name: str

    async def offers(self) -> list[Offer]: ...
    async def data_centers(self) -> dict[int, str]: ...  # numbers, and names to read
    async def templates(self) -> dict[int, str]: ...
    async def servers(self) -> list[Machine]: ...
    async def server(self, server_id: int) -> Machine: ...
    async def subscriptions(self) -> list[Subscription]: ...
    async def buy(self, wanted: Purchase) -> Done: ...
    async def renew(self, subscription_id: str) -> Done: ...
    async def stop_renewing(self, subscription_id: str) -> None: ...
    async def set_up(self, server_id: int, wanted: Purchase) -> Machine: ...
    async def add_script(self, name: str, text: str) -> int: ...
    async def drop_script(self, script_id: int) -> None: ...
    async def close_doors(self, server_id: int, main: str) -> None: ...
    async def close(self) -> None: ...
