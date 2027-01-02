"""Sends letters the way that nearly every email service understands."""

import asyncio
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, parseaddr

from store_builder.mail.base import Left, Letter, MailUnavailable

SAFE_FROM_THE_START = 465


class _MaybeSent(Exception):
    """The connection broke while the letter was handed over."""


def _hand_over(server: smtplib.SMTP, message: EmailMessage) -> None:
    try:
        server.send_message(message)
    except smtplib.SMTPServerDisconnected:
        raise _MaybeSent("SMTPServerDisconnected") from None
    except smtplib.SMTPException:
        raise  # it said no
    except OSError as problem:
        raise _MaybeSent(type(problem).__name__) from None


class SmtpMail:
    name = "smtp"
    safe_to_repeat = False
    gap = 0.0

    def __init__(
        self, host: str, port: int, user: str, password: str, sender: str, timeout: float = 20
    ) -> None:
        self._host, self._port, self._timeout = host, port, timeout
        self._user, self._password, self._sender = user, password, sender

    async def send(self, letter: Letter) -> list[Left]:
        try:
            await asyncio.to_thread(self._send, self._message(letter))
        except _MaybeSent as problem:
            raise MailUnavailable(str(problem), maybe=True) from None
        except (OSError, smtplib.SMTPException, ValueError) as problem:
            # Its own words may repeat the address or the password, so only the kind is kept.
            raise MailUnavailable(type(problem).__name__) from None
        return []

    def _message(self, letter: Letter) -> EmailMessage:
        message = EmailMessage()
        name, address = parseaddr(self._sender)
        message["From"] = formataddr((letter.sender or name, address))
        message["To"] = letter.to
        message["Subject"] = letter.subject
        message["Date"] = formatdate()
        message["Message-ID"] = make_msgid(domain=parseaddr(self._sender)[1].partition("@")[2])
        message["Auto-Submitted"] = "auto-generated"  # keeps "I am on holiday" answers away
        if letter.answers_to:
            message["Reply-To"] = letter.answers_to
        message.set_content(letter.text)
        if letter.html:
            message.add_alternative(letter.html, subtype="html")
        return message

    def _send(self, message: EmailMessage) -> None:
        checked = ssl.create_default_context()
        if self._port == SAFE_FROM_THE_START:
            with smtplib.SMTP_SSL(
                self._host, self._port, timeout=self._timeout, context=checked
            ) as server:
                server.login(self._user, self._password)
                _hand_over(server, message)
            return
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as server:
            server.starttls(context=checked)
            server.login(self._user, self._password)
            _hand_over(server, message)
