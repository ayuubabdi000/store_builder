"""What Store Builder needs of a payment service, whichever it is (007).

The service never holds the money, and neither do we: it goes from the owner's wallet to the
operator's. Adapters make one attempt and never retry, because the caller decides about that.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

Coin = tuple[str, str]  # network, coin


class PaymentsAway(Exception):
    """It may work later. `after` is how many seconds the service wants us to wait."""

    def __init__(self, reason: str, after: float = 0) -> None:
        super().__init__(reason)
        self.after = after


class PaymentsRefused(Exception):
    """It will not work again before somebody changes something, such as the key."""


class PaymentMissing(Exception):
    """The service does not know this payment."""


@dataclass(frozen=True)
class Order:
    """What the service gets to know. No name, no email address, and no store."""

    reference: str
    amount: Decimal
    coin: Coin
    message_url: str
    back_url: str


@dataclass(frozen=True)
class Made:
    id: str
    url: str
    due: Decimal
    offset: Decimal
    expires_at: datetime


@dataclass(frozen=True)
class Seen:
    """A payment as the service sees it now."""

    id: str
    reference: str | None
    is_test: bool
    status: str
    paid: bool
    chain: str | None
    token: str | None
    expected: Decimal | None
    received: Decimal | None
    tx: str | None


class PaymentService(Protocol):
    name: str
    is_test: bool

    async def create(self, order: Order) -> Made: ...
    async def read(self, payment_id: str) -> Seen: ...
    async def close(self) -> None: ...
