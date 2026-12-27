"""Open sign-up: nobody learns who has an account, and fakes cost nothing (FR-335 to FR-337)."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from argon2 import PasswordHasher
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.auth import routes, service
from store_builder.core.database import AccessData, LeavingData, SignUpData
from store_builder.operator.command import invite, link
from tests.conftest import ORIGIN
from tests.letters import Mailbox, key_in
from tests.shop import API

AUTH, PASSWORD, OTHER = f"{API}/auth", "a long test password", "another long password"
EMAIL = "amina@example.com"


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hundreds of passwords are made here."""
    monkeypatch.setattr(service, "_hasher", PasswordHasher(1, 8, 1))


@pytest.fixture
def post(app: FastAPI, client: TestClient, tmp_path: Path) -> Mailbox:
    app.state.settings.mail_provider = "pretend"
    app.state.settings.allowed_emails = "boss@example.com"
    return Mailbox(app, client, tmp_path)


@pytest.fixture
def opened(post: Mailbox) -> Mailbox:
    post.call(SignUpData(post.db).switch, "open")
    return post


def join(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> Any:
    return client.post(f"{AUTH}/register", json={"email": email, "password": password})


def sign_in(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> Any:
    return client.post(f"{AUTH}/sign-in", json={"email": email, "password": password})


def use(client: TestClient, key: str, password: str | None = PASSWORD) -> Any:
    more = {"password": password} if password else {}
    return client.post(f"{AUTH}/links", json={"key": key, **more})


def browser(app: FastAPI, client: TestClient) -> TestClient:
    other = TestClient(app, headers={"Origin": ORIGIN})
    other.portal = client.portal
    return other


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def count(post: Mailbox, name: str, query: Any = None) -> int:
    async def go() -> int:
        return await post.db[name].count_documents(query or {})

    return post.call(go)


def test_closed_at_the_start(client: TestClient, post: Mailbox) -> None:
    assert client.get(f"{AUTH}/options").json()["open"] is False
    refused = join(client)
    assert refused.status_code == 403 and code(refused) == "sign_up_closed"
    assert count(post, "users") == 0


def test_the_first_link(client: TestClient, opened: Mailbox) -> None:
    options = client.get(f"{AUTH}/options").json()
    assert options["open"] is True and options["by_invitation"] is False
    answer = join(client)
    assert answer.status_code == 202 and not client.cookies
    assert sign_in(client).status_code == 401
    key = opened.key(EMAIL)
    seen = client.post(f"{AUTH}/links/look", json={"key": key}).json()
    assert seen == {"kind": "join", "email": EMAIL}
    assert use(client, key, None).status_code == 422
    assert code(use(client, key, OTHER)) == "wrong_password"
    assert use(client, key).status_code == 200
    account = client.get(f"{API}/account").json()  # signed in at once
    assert account["email"] == EMAIL and account["confirmed"] is True
    assert client.post(f"{API}/workspaces", json={"name": "Honey"}).status_code == 201
    assert use(client, key).status_code == 410


def test_nobody_learns_who_has_an_account(
    app: FastAPI, client: TestClient, opened: Mailbox
) -> None:
    join(client)
    assert use(client, opened.key(EMAIL)).status_code == 200
    stranger = browser(app, client)
    known, new = join(stranger, password=OTHER), join(stranger, "new@example.com", OTHER)
    assert known.status_code == new.status_code == 202 and known.content == new.content
    assert known.headers.keys() == new.headers.keys()
    tries = [sign_in(stranger, one, OTHER) for one in (EMAIL, "new@example.com")]
    assert tries[0].status_code == tries[1].status_code == 401
    assert tries[0].content == tries[1].content
    # The person learns it from a message, which has no link that does something.
    letter = opened.letters(EMAIL)[-1]
    assert "already" in letter["text"] and "/link#" not in letter["text"]
    assert sign_in(browser(app, client)).status_code == 200  # the password is still the old one


def test_somebody_elses_address(app: FastAPI, client: TestClient, opened: Mailbox) -> None:
    """A stranger signs up with Amina's address, and hopes that she opens the link."""
    stranger, amina = browser(app, client), browser(app, client)
    join(stranger, password=OTHER)
    first = opened.key(EMAIL)
    assert code(use(amina, first)) == "wrong_password"
    assert sign_in(stranger, password=OTHER).status_code == 401
    # She signs up herself. Only her password counts, and the first link is over.
    join(amina)
    second = opened.key(EMAIL)
    assert use(stranger, first, OTHER).status_code == 410
    assert use(amina, second).status_code == 200
    assert sign_in(stranger, password=OTHER).status_code == 401
    assert count(opened, "users") == 1


def test_a_forgotten_password_also_confirms(client: TestClient, opened: Mailbox) -> None:
    join(client, password=OTHER)
    client.post(f"{AUTH}/forgot", json={"email": EMAIL})
    key = opened.key(EMAIL)
    assert use(client, key).json()["kind"] == "password"
    assert sign_in(client).status_code == 200
    assert client.get(f"{API}/account").json()["confirmed"] is True


def test_an_invitation_comes_first(app: FastAPI, client: TestClient, opened: Mailbox) -> None:
    """Nobody can block a person by signing up with their address."""
    join(client, password=OTHER)
    made = opened.call(invite, AccessData(opened.db), app.state.settings, EMAIL)
    body = {"email": EMAIL, "password": PASSWORD, "invite": key_in(made)}
    assert client.post(f"{AUTH}/register", json=body).status_code == 201
    assert count(opened, "users") == 1
    assert sign_in(browser(app, client), password=OTHER).status_code == 401


def test_a_link_from_the_operator(app: FastAPI, client: TestClient, opened: Mailbox) -> None:
    join(client)
    made = opened.call(link, AccessData(opened.db), app.state.settings, EMAIL, "confirm")
    assert use(client, key_in(made)).json()["kind"] == "join"


def test_few_messages_for_one_address(client: TestClient, opened: Mailbox) -> None:
    assert {join(client).status_code for _ in range(12)} == {202}
    assert len(opened.letters(EMAIL)) <= 5


def test_fifty_people_behind_one_address(app: FastAPI, client: TestClient, opened: Mailbox) -> None:
    people = [f"person{n}@example.com" for n in range(50)]
    assert {join(client, one).status_code for one in people} == {202}
    opened.deliver()
    letters = [json.loads(one.read_text("utf-8")) for one in opened.folder.glob("*.json")]
    keys = {one["to"]: key_in(one["text"]) for one in letters}
    for one in people:
        phone = browser(app, client)
        phone.post(f"{AUTH}/links/look", json={"key": keys[one]})
        assert use(phone, keys[one]).status_code == 200, one
    assert count(opened, "users", {"confirmed_at": {"$exists": True}}) == 50


def test_a_thousand_fakes(
    app: FastAPI, client: TestClient, opened: Mailbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    turn = iter(range(100_000))
    monkeypatch.setattr(routes, "visitor", lambda _: f"10.0.{next(turn)}")
    answers = [join(client, f"fake{n}@example.com").status_code for n in range(1000)]
    assert answers == [202] * 200 + [403] * 800
    assert count(opened, "users") == 200
    # Nothing that costs money was used, and nobody can sign in.
    for name in ("jobs", "usage", "workspaces", "sessions"):
        assert count(opened, name) == 0
    state = opened.call(SignUpData(opened.db).state)
    assert state == {"sign_up": "closed", "closed_itself": True}
    app.state.settings.watch_key = SecretStr("watcher")
    seen = client.get("/status", headers={"X-Watch-Key": "watcher"})
    assert "sign_up" in seen.json()["parts"]
    # The alarm ends when the operator has decided.
    opened.call(SignUpData(opened.db).switch, "closed")
    assert opened.call(SignUpData(opened.db).state)["closed_itself"] is False


def test_fakes_disappear(app: FastAPI, client: TestClient, opened: Mailbox) -> None:
    for one in ("old@example.com", "young@example.com", EMAIL):
        join(client, one)
    assert use(client, opened.key(EMAIL)).status_code == 200
    now = datetime.now(UTC)

    async def age() -> None:
        for one in ("old@example.com", EMAIL):
            change = {"$set": {"created_at": now - timedelta(days=7, minutes=1)}}
            await opened.db["users"].update_one({"email": one}, change)

    opened.call(age)
    leaving = LeavingData(opened.db)
    assert opened.call(leaving.delete_fakes, now) == 1
    assert opened.call(leaving.delete_fakes, now) == 0
    assert count(opened, "users", {"email": {"$in": ["young@example.com", EMAIL]}}) == 2
    assert count(opened, "links", {"email": "old@example.com"}) == 0
    assert count(opened, "messages", {"email": "old@example.com"}) == 0


def test_closing_works_at_once(app: FastAPI, client: TestClient, opened: Mailbox) -> None:
    join(client)
    assert use(client, opened.key(EMAIL)).status_code == 200
    opened.call(SignUpData(opened.db).switch, "closed")
    assert code(join(browser(app, client), "late@example.com")) == "sign_up_closed"
    assert client.get(f"{API}/account").status_code == 200  # an owner notices nothing


def test_without_messages_it_is_closed(app: FastAPI, client: TestClient, opened: Mailbox) -> None:
    app.state.settings.mail_provider = "off"
    assert client.get(f"{AUTH}/options").json()["open"] is False
    assert code(join(client)) == "sign_up_closed"
