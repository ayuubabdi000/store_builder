"""What a mail service must offer."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Letter:
    to: str
    subject: str
    text: str


class MailUnavailable(Exception):
    """It was not sent. The text never holds a part of the letter."""


class Mail(Protocol):
    @property
    def name(self) -> str: ...

    async def send(self, letter: Letter) -> None:
        """Raises MailUnavailable if the service did not take it."""
