"""Sends letters the way that nearly every email service understands."""

import asyncio
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

from store_builder.mail.base import Letter, MailUnavailable

SAFE_FROM_THE_START = 465


class SmtpMail:
    name = "smtp"

    def __init__(
        self, host: str, port: int, user: str, password: str, sender: str, timeout: float = 20
    ) -> None:
        self._host, self._port, self._timeout = host, port, timeout
        self._user, self._password, self._sender = user, password, sender

    async def send(self, letter: Letter) -> None:
        try:
            await asyncio.to_thread(self._send, self._message(letter))
        except (OSError, smtplib.SMTPException, ValueError) as problem:
            # Its own words may repeat the address or the password, so only the kind is kept.
            raise MailUnavailable(type(problem).__name__) from None

    def _message(self, letter: Letter) -> EmailMessage:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = letter.to
        message["Subject"] = letter.subject
        message["Date"] = formatdate()
        message["Message-ID"] = make_msgid(domain=parseaddr(self._sender)[1].partition("@")[2])
        message["Auto-Submitted"] = "auto-generated"  # keeps "I am on holiday" answers away
        message.set_content(letter.text)
        return message

    def _send(self, message: EmailMessage) -> None:
        checked = ssl.create_default_context()
        if self._port == SAFE_FROM_THE_START:
            with smtplib.SMTP_SSL(
                self._host, self._port, timeout=self._timeout, context=checked
            ) as server:
                server.login(self._user, self._password)
                server.send_message(message)
            return
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as server:
            server.starttls(context=checked)
            server.login(self._user, self._password)
            server.send_message(message)
