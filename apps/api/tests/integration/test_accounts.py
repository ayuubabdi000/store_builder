"""Links, passwords, addresses, and sessions (FR-301 to FR-307)."""

import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.accounts.links import ADDRESS
from store_builder.core.database import AccessData
from store_builder.operator.command import Refused, address, invite, link
from tests.conftest import ORIGIN
from tests.letters import Mailbox, key_in
from tests.shop import API

EMAIL, PASSWORD = "amina@example.com", "a long test password"
NEW = "another long password"
AUTH = f"{API}/auth"


@pytest.fixture
def post(app: FastAPI, client: TestClient, tmp_path: Path) -> Mailbox:
    app.state.settings.mail_provider = "pretend"
    return Mailbox(app, client, tmp_path)


@pytest.fixture
def amina(client: TestClient, post: Mailbox) -> TestClient:
    made = client.post(f"{AUTH}/register", json={"email": EMAIL, "password": PASSWORD})
    assert made.status_code == 201, made.text
    return client


def browser(app: FastAPI, client: TestClient) -> TestClient:
    other = TestClient(app, headers={"Origin": ORIGIN})
    other.portal = client.portal
    return other


def sign_in(client: TestClient, password: str = PASSWORD, email: str = EMAIL) -> int:
    body = {"email": email, "password": password}
    return client.post(f"{AUTH}/sign-in", json=body).status_code


def use(client: TestClient, key: str, **more: Any) -> Any:
    return client.post(f"{AUTH}/links", json={"key": key, **more})


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def me(client: TestClient) -> dict:
    return client.get(f"{API}/account").json()


def test_confirming_an_address(amina: TestClient, post: Mailbox) -> None:
    assert me(amina)["confirmed"] is False
    key = post.key(EMAIL)
    looked = amina.post(f"{AUTH}/links/look", json={"key": key})
    assert looked.json() == {"kind": "confirm", "email": EMAIL}
    assert me(amina)["confirmed"] is False  # looking uses nothing
    assert use(amina, key).json()["kind"] == "confirm"
    assert me(amina)["confirmed"] is True
    again = use(amina, key)
    assert again.status_code == 410 and code(again) == "link_over"
    # Nothing more to confirm.
    assert amina.post(f"{AUTH}/confirm").status_code == 202
    assert len(post.letters(EMAIL)) == 1


def test_a_new_link_ends_the_earlier_one(amina: TestClient, post: Mailbox) -> None:
    first = post.key(EMAIL)
    assert amina.post(f"{AUTH}/confirm").status_code == 202
    second = post.key(EMAIL)
    assert first != second
    assert use(amina, first).status_code == 410
    assert use(amina, second).status_code == 200


def test_a_forgotten_password(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    phone, stranger = browser(app, amina), browser(app, amina)
    assert sign_in(phone) == 200
    asked = stranger.post(f"{AUTH}/forgot", json={"email": EMAIL.upper()})
    assert asked.status_code == 202
    key = post.key(EMAIL)
    short = use(stranger, key, password="short")
    assert short.status_code == 422 and list(short.json()["error"]["fields"]) == ["password"]
    assert use(stranger, key).status_code == 422  # nothing is used up without a password
    assert use(stranger, key, password=NEW).json()["kind"] == "password"
    # Everybody who was signed in is out, also a thief.
    assert amina.get(f"{AUTH}/me").status_code == phone.get(f"{AUTH}/me").status_code == 401
    assert sign_in(amina) == 401 and sign_in(amina, NEW) == 200
    assert use(stranger, key, password=PASSWORD).status_code == 410
    assert "password" in post.letters(EMAIL)[-1]["subject"].lower()


def test_nobody_learns_who_has_an_account(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    stranger = browser(app, amina)
    known, unknown = (
        stranger.post(f"{AUTH}/forgot", json={"email": email})
        for email in (EMAIL, "nobody@example.com")
    )
    assert known.status_code == unknown.status_code == 202 and known.content == unknown.content
    assert post.letters("nobody@example.com") == []

    async def left() -> int:
        return await post.db["messages"].count_documents({"email": "nobody@example.com"})

    assert post.call(left) == 0  # what a stranger typed is not kept
    app.state.settings.allowed_emails = "operator@example.com"
    answers = [
        stranger.post(f"{AUTH}/register", json={"email": email, "password": PASSWORD})
        for email in (EMAIL, "nobody@example.com")
    ]
    assert [one.status_code for one in answers] == [403, 403]
    assert answers[0].content == answers[1].content
    app.state.settings.allowed_emails = EMAIL
    listed = stranger.post(f"{AUTH}/register", json={"email": EMAIL, "password": PASSWORD})
    assert listed.content == answers[0].content
    # Nor from asking for a new address that somebody else has.
    other = browser(app, amina)
    app.state.settings.allowed_emails = ""
    other.post(f"{AUTH}/register", json={"email": "yusuf@example.com", "password": PASSWORD})
    replies = [
        other.post(f"{API}/account/email", json={"email": email, "password": PASSWORD})
        for email in (EMAIL, "free@example.com")
    ]
    assert replies[0].status_code == replies[1].status_code == 202
    assert replies[0].content == replies[1].content


def test_asking_again_and_again(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    stranger = browser(app, amina)
    answers = {
        stranger.post(f"{AUTH}/forgot", json={"email": EMAIL}).status_code for _ in range(12)
    }
    assert answers == {202}
    # A few at most, and a few more if a new quarter of an hour began meanwhile.
    letters = [one for one in post.letters(EMAIL) if "/link#" in one["text"]]
    assert len(letters) - 1 <= 6


def test_an_old_link(amina: TestClient, post: Mailbox) -> None:
    key = post.key(EMAIL)

    async def age() -> None:
        old = {"$set": {"expires_at": datetime.now(UTC) - timedelta(seconds=1)}}
        await post.db["links"].update_many({}, old)

    post.call(age)
    assert use(amina, key).status_code == 410
    unknown = use(amina, "x" * 43)
    assert unknown.status_code == 410 and unknown.content == use(amina, key).content


def test_two_people_use_a_link_at_once(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    amina.post(f"{AUTH}/forgot", json={"email": EMAIL})
    key = post.key(EMAIL)
    people = [browser(app, amina) for _ in range(5)]
    with ThreadPoolExecutor(5) as pool:
        answers = list(
            pool.map(lambda p: use(p[1], key, password=f"{NEW} {p[0]}").status_code,
                     enumerate(people))
        )  # fmt: skip
    assert sorted(answers) == [200, 410, 410, 410, 410]


def test_changing_the_password(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    phone = browser(app, amina)
    sign_in(phone)
    path = f"{API}/account/password"
    wrong = amina.post(path, json={"password": "not my password", "new": NEW})
    assert wrong.status_code == 403 and code(wrong) == "wrong_password"
    assert amina.post(path, json={"password": PASSWORD, "new": "short"}).status_code == 422
    assert phone.get(f"{AUTH}/me").status_code == 200
    assert amina.post(path, json={"password": PASSWORD, "new": NEW}).status_code == 204
    assert amina.get(f"{AUTH}/me").status_code == 200  # this browser stays
    assert phone.get(f"{AUTH}/me").status_code == 401
    assert sign_in(phone) == 401 and sign_in(phone, NEW) == 200
    assert "/link#" not in post.letters(EMAIL)[-1]["text"]


def test_a_new_password_ends_open_links(amina: TestClient, post: Mailbox) -> None:
    amina.post(f"{AUTH}/forgot", json={"email": EMAIL})
    key = post.key(EMAIL)
    amina.post(f"{API}/account/password", json={"password": PASSWORD, "new": NEW})
    assert use(amina, key, password="a third long password").status_code == 410


def test_changing_the_address(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    old_confirm = post.key(EMAIL)
    path = f"{API}/account/email"
    fresh = "new@example.com"
    assert amina.post(path, json={"email": fresh, "password": "wrong"}).status_code == 403
    assert amina.post(path, json={"email": fresh, "password": PASSWORD}).status_code == 202
    assert me(amina)["email"] == EMAIL  # only after it is confirmed
    assert use(browser(app, amina), post.key(fresh)).json()["kind"] == "new_email"
    account = me(amina)
    assert account["email"] == fresh and account["confirmed"] is True
    assert fresh not in post.letters(EMAIL)[-1]["text"]  # the old address learns that it changed
    assert sign_in(browser(app, amina)) == 401
    assert sign_in(browser(app, amina), email=fresh) == 200
    assert use(amina, old_confirm).status_code == 410  # it was for the old address


def test_an_address_that_somebody_else_took(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    amina.post(f"{API}/account/email", json={"email": "wanted@example.com", "password": PASSWORD})
    key = post.key("wanted@example.com")
    other = browser(app, amina)
    other.post(f"{AUTH}/register", json={"email": "wanted@example.com", "password": PASSWORD})
    assert use(amina, key).status_code == 410
    assert me(amina)["email"] == EMAIL and me(other)["email"] == "wanted@example.com"


def test_signing_out_everywhere(app: FastAPI, amina: TestClient) -> None:
    phone, other = browser(app, amina), browser(app, amina)
    sign_in(phone)
    other.post(f"{AUTH}/register", json={"email": "yusuf@example.com", "password": PASSWORD})
    assert amina.post(f"{AUTH}/sign-out-everywhere").status_code == 204
    assert amina.get(f"{AUTH}/me").status_code == phone.get(f"{AUTH}/me").status_code == 401
    assert other.get(f"{AUTH}/me").status_code == 200


def test_everybody_is_signed_out(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    phone, key = browser(app, amina), post.key(EMAIL)
    sign_in(phone)
    assert post.call(AccessData(post.db).end_all_access) == 2
    assert amina.get(f"{AUTH}/me").status_code == phone.get(f"{AUTH}/me").status_code == 401
    assert use(amina, key).status_code == 410
    assert sign_in(amina) == 200


def test_the_language_is_kept(amina: TestClient, post: Mailbox) -> None:
    assert me(amina)["language"] == "en"
    english = post.letters(EMAIL)[-1]["subject"]
    assert amina.patch(f"{API}/account", json={"language": "so"}).json()["language"] == "so"
    assert amina.patch(f"{API}/account", json={"language": "xx"}).status_code == 422
    amina.post(f"{AUTH}/confirm")
    assert post.letters(EMAIL)[-1]["subject"] != english


def test_without_an_email_service(app: FastAPI, client: TestClient, tmp_path: Path) -> None:
    """The operator makes links on the server, and hands them over."""
    post = Mailbox(app, client, tmp_path)
    settings = app.state.settings
    settings.allowed_emails = "operator@example.com"
    assert client.get(f"{AUTH}/options").json() == {
        "mail": False,
        "by_invitation": True,
        "open": False,
        "terms": None,
    }
    access = AccessData(post.db)
    invited = key_in(post.call(invite, access, settings, "Amina@example.com"))
    assert client.post(f"{AUTH}/links/look", json={"key": invited}).json() == {
        "kind": "invite", "email": EMAIL,
    }  # fmt: skip
    body = {"email": EMAIL, "password": PASSWORD, "language": "so"}
    wrong = client.post(
        f"{AUTH}/register", json={**body, "email": "x@example.com", "invite": invited}
    )
    assert wrong.status_code == 403
    assert client.post(f"{AUTH}/register", json={**body, "invite": invited}).status_code == 201
    assert me(client)["language"] == "so" and me(client)["confirmed"] is False
    again = {**body, "email": EMAIL, "invite": invited}
    assert client.post(f"{AUTH}/register", json=again).status_code == 410

    confirm = key_in(post.call(link, access, settings, EMAIL, "confirm"))
    assert use(client, confirm).status_code == 200 and me(client)["confirmed"] is True
    reset = key_in(post.call(link, access, settings, EMAIL, "password"))
    assert use(client, reset, password=NEW).status_code == 200
    assert sign_in(client, NEW) == 200
    moved = key_in(post.call(address, access, settings, EMAIL, "moved@example.com"))
    assert use(client, moved).status_code == 200 and me(client)["email"] == "moved@example.com"
    for problem in (
        lambda: post.call(invite, access, settings, "moved@example.com"),
        lambda: post.call(link, access, settings, "nobody@example.com", "password"),
        lambda: post.call(invite, access, settings, "no address"),
    ):
        with pytest.raises(Refused):
            problem()

    async def read() -> list[dict]:
        return await post.db["operator_log"].find().to_list()

    log = post.call(read)
    assert [one["action"] for one in log] == ["invited", "link_made", "link_made", "link_made"]
    assert "@" not in str(log)
    # Nothing waits for a service that does not exist, and an address needs one.
    assert client.post(f"{AUTH}/confirm").status_code == 409
    asked = client.post(f"{API}/account/email", json={"email": "a@b.example", "password": NEW})
    assert asked.status_code == 409 and code(asked) == "mail_off"
    assert client.post(f"{AUTH}/forgot", json={"email": EMAIL}).status_code == 202

    async def messages() -> int:
        return await post.db["messages"].count_documents({})

    assert post.call(messages) == 0


def test_no_key_is_saved(amina: TestClient, post: Mailbox) -> None:
    amina.post(f"{AUTH}/forgot", json={"email": EMAIL})
    key = post.key(EMAIL)
    assert len(key) >= 43 and ADDRESS.endswith("#")

    async def everything() -> str:
        names = ("users", "links", "messages", "sessions", "operator_log")
        return "".join([repr(await post.db[name].find().to_list()) for name in names])

    text = post.call(everything)
    assert key not in text and repr(hashlib.sha256(key.encode()).digest())[2:-1] in text
