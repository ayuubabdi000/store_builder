"""What a mail service must offer."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID


@dataclass(frozen=True)
class Letter:
    to: str
    subject: str
    text: str
    html: str = ""  # the same words with a look. Empty: only text.
    kind: str = ""
    number: UUID | None = None  # of the message. The same one is never delivered twice.
    sender: str = ""  # the name before our address, if it is not ours
    answers_to: str = ""
    news: str = ""  # which list it belongs to. Only a newsletter has one.


@dataclass(frozen=True)
class Left:
    """What the service says is left of an hour, a day, or a month."""

    span: Literal["hour", "day", "month"]
    limit: int
    left: int
    until: datetime


class MailUnavailable(Exception):
    """It was not sent, and can be tried again. The text never holds a part of the letter.

    `maybe`: the answer got lost, so it could have been sent after all.
    `after`: how many seconds the service wants us to wait.
    """

    def __init__(self, reason: str, *, maybe: bool = False, after: float | None = None) -> None:
        super().__init__(reason)
        self.maybe, self.after = maybe, after


class MailRefused(Exception):
    """This letter can never be sent. `address`: because of whom it is for."""

    def __init__(self, reason: str, *, address: bool = False) -> None:
        super().__init__(reason)
        self.address = address


class MailPaused(Exception):
    """Nothing can be sent for a while. `wrong`: until the operator corrects a setting."""

    def __init__(self, reason: str, until: datetime, *, wrong: bool = False) -> None:
        super().__init__(reason)
        self.until, self.wrong = until, wrong


class Mail(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def safe_to_repeat(self) -> bool:
        """Whether the same number twice reaches the person only once."""
        ...

    @property
    def gap(self) -> float:
        """Seconds between two letters."""
        ...

    async def send(self, letter: Letter) -> list[Left]:
        """Raises MailUnavailable, MailRefused, or MailPaused if the service did not take it."""
        ...
