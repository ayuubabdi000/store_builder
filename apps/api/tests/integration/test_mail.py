"""Sending messages, and services that do not work (FR-306, NFR-304, NFR-306)."""

import logging
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.core.config import Settings
from store_builder.core.logging import JsonFormatter
from store_builder.mail.base import Letter, MailUnavailable
from store_builder.mail.providers import open_mail
from store_builder.mail.sending import WITH_LINK
from store_builder.mail.smtp import SmtpMail
from store_builder.mail.texts import KINDS, TEXTS, write
from tests.letters import Mailbox, key_in
from tests.shop import API

EMAIL, PASSWORD = "amina@example.com", "a long test password"


@pytest.fixture
def post(app: FastAPI, client: TestClient, tmp_path: Path) -> Mailbox:
    app.state.settings.mail_provider = "pretend"
    return Mailbox(app, client, tmp_path)


def register(client: TestClient) -> None:
    body = {"email": EMAIL, "password": PASSWORD}
    assert client.post(f"{API}/auth/register", json=body).status_code == 201


class Broken:
    name = "broken"
    safe_to_repeat = True
    gap = 0.0

    def __init__(self) -> None:
        self.seen: list[Letter] = []

    async def send(self, letter: Letter) -> None:
        self.seen.append(letter)
        raise MailUnavailable("it does not answer")


def test_a_service_that_fails(
    client: TestClient, post: Mailbox, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    good, post.mail = post.mail, Broken()
    register(client)  # nobody waits for the service
    post.deliver()
    assert len(post.mail.seen) == 1  # it is tried again later, and not at once

    async def soon() -> None:
        await post.db["messages"].update_many({}, {"$set": {"next_at": datetime.now(UTC)}})

    for _ in range(8):
        post.call(soon)
        post.deliver()
    assert len(post.mail.seen) == 9  # it goes on for 3 days (test_sending.py)
    for letter in post.mail.seen:
        key = key_in(letter.text)
        written = "".join(JsonFormatter().format(record) for record in caplog.records)
        assert key not in written and EMAIL not in written
    # Only the newest link would work, and a new request works as before.
    post.mail = good
    client.post(f"{API}/auth/confirm")
    assert client.post(f"{API}/auth/links", json={"key": post.key(EMAIL)}).status_code == 200


def test_important_changes_are_reported(client: TestClient, post: Mailbox) -> None:
    register(client)
    before = len(post.letters(EMAIL))
    client.post(f"{API}/account/deletion", json={"password": PASSWORD})
    client.delete(f"{API}/account/deletion")
    new = {"password": PASSWORD, "new": "another long password"}
    client.post(f"{API}/account/password", json=new)
    letters = post.letters(EMAIL)[before:]
    assert len(letters) == 3 and len({one["subject"] for one in letters}) == 3
    assert not any("/link#" in one["text"] or "password123" in one["text"] for one in letters)


def test_a_deleted_account_gets_no_message(client: TestClient, post: Mailbox) -> None:
    register(client)

    async def remove() -> None:
        await post.db["users"].delete_many({})

    post.call(remove)
    assert post.letters(EMAIL) == []


@pytest.mark.parametrize("language", ["en", "so"])
@pytest.mark.parametrize("kind", KINDS)
def test_every_message_in_both_languages(kind: str, language: str) -> None:
    letter = write(kind, language, EMAIL, "https://store.example/link#KEY", "https://store.example")
    assert letter.to == EMAIL and letter.subject and "\n" not in letter.subject
    assert "{" not in letter.text and "{" not in letter.subject
    needs_link = kind in WITH_LINK
    assert ("https://store.example/link#KEY" in letter.text) == needs_link
    assert set(TEXTS["en"]) == set(TEXTS["so"]) == set(KINDS)


class Server:
    """Stands for the mail service."""

    sent: list[EmailMessage] = []  # noqa: RUF012
    calls: list[Any] = []  # noqa: RUF012

    def __init__(self, host: str, port: int, **_: Any) -> None:
        self.calls.append((type(self).__name__, host, port))

    def __enter__(self) -> "Server":
        return self

    def __exit__(self, *_: object) -> None: ...

    def starttls(self, **_: Any) -> None:
        self.calls.append("starttls")

    def login(self, user: str, password: str) -> None:
        self.calls.append(("login", user, password))

    def send_message(self, message: EmailMessage) -> None:
        self.sent.append(message)


@pytest.mark.parametrize("port", [465, 587])
async def test_the_real_way(port: int, monkeypatch: pytest.MonkeyPatch) -> None:
    Server.sent, Server.calls = [], []
    monkeypatch.setattr("smtplib.SMTP", type("Plain", (Server,), {}))
    monkeypatch.setattr("smtplib.SMTP_SSL", type("Safe", (Server,), {}))
    mail = SmtpMail("mail.example", port, "user", "key", "Store Builder <hello@store.example>")
    await mail.send(Letter(EMAIL, "Dhagsan: ka warran?", "Qoraal\n"))
    [message] = Server.sent
    assert message["To"] == EMAIL and message["Subject"] == "Dhagsan: ka warran?"
    assert message["From"] == "Store Builder <hello@store.example>" and message["Message-ID"]
    assert message["Auto-Submitted"] == "auto-generated"
    # Always over a safe connection, and signed in only after that.
    safe = [("Safe", "mail.example", 465)] if port == 465 else [("Plain", "mail.example", 587)]
    assert Server.calls == [*safe, *(["starttls"] if port == 587 else []), ("login", "user", "key")]
    with pytest.raises(MailUnavailable):
        await mail.send(Letter(f"{EMAIL}\nBcc: x@example.com", "x", "x"))


async def test_a_service_that_is_not_there() -> None:
    mail = SmtpMail("127.0.0.1", 9, "user", "key", "a@example.com", timeout=1)
    with pytest.raises(MailUnavailable):
        await mail.send(Letter(EMAIL, "x", "x"))


def settings(**changes: Any) -> Settings:
    return Settings(_env_file=None, app_env="test", mongodb_uri=SecretStr("mongodb://x"), **changes)


def test_settings(tmp_path: Path) -> None:
    assert open_mail(settings()) is None
    assert open_mail(settings(mail_provider="pretend", mail_folder=str(tmp_path))) is not None
    whole = {"mail_host": "m", "mail_user": "u", "mail_password": "p", "mail_from": "a@b.example"}
    chosen = open_mail(settings(mail_provider="smtp", **whole))
    assert chosen is not None and chosen.name == "smtp"
    for missing in whole:
        with pytest.raises(ValueError, match=missing.upper()):
            open_mail(settings(mail_provider="smtp", **{**whole, missing: ""}))
