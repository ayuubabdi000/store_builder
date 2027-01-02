from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.app import create_app
from store_builder.core.config import Settings
from store_builder.core.database import Database

API = "/api/v1/auth"
EMAIL = "owner@example.com"
PASSWORD = "a long test password"
ACCOUNT = {"email": EMAIL, "password": PASSWORD}


def code(response) -> str:
    return response.json()["error"]["code"]


def test_register_sign_out_and_sign_in(client: TestClient) -> None:
    created = client.post(f"{API}/register", json=ACCOUNT)
    assert created.status_code == 201
    assert set(created.json()) == {"id", "email", "terms_needed", "blocked"}
    assert client.get(f"{API}/me").json() == created.json()

    assert client.post(f"{API}/sign-out").status_code == 204
    assert client.get(f"{API}/me").status_code == 401

    assert client.post(f"{API}/sign-in", json=ACCOUNT).status_code == 200
    assert client.get(f"{API}/me").json()["email"] == EMAIL


def test_sign_out_ends_the_session_on_the_server(client: TestClient) -> None:
    client.post(f"{API}/register", json=ACCOUNT)
    stolen = client.cookies["sb_session"]
    client.post(f"{API}/sign-out")
    client.cookies.set("sb_session", stolen)
    assert client.get(f"{API}/me").status_code == 401


def test_signing_in_replaces_the_old_session(client: TestClient) -> None:
    client.post(f"{API}/register", json=ACCOUNT)
    old = client.cookies["sb_session"]
    client.post(f"{API}/sign-in", json=ACCOUNT)
    assert client.cookies["sb_session"] != old
    client.cookies.clear()
    client.cookies.set("sb_session", old)
    assert client.get(f"{API}/me").status_code == 401


async def test_expired_session_is_refused(client: TestClient, admin_db: Database) -> None:
    client.post(f"{API}/register", json=ACCOUNT)
    past = datetime.now(UTC) - timedelta(seconds=1)
    await admin_db["sessions"].update_many({}, {"$set": {"expires_at": past}})
    assert client.get(f"{API}/me").status_code == 401


async def test_neither_password_nor_token_is_stored(client: TestClient, admin_db: Database) -> None:
    client.post(f"{API}/register", json=ACCOUNT)
    user = await admin_db["users"].find_one({})
    session = await admin_db["sessions"].find_one({})
    assert user and session
    assert user["password_hash"].startswith("$argon2id$")
    assert PASSWORD not in str(user)
    assert client.cookies["sb_session"] not in str(session)


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    client.post(f"{API}/register", json=ACCOUNT)
    wrong = client.post(f"{API}/sign-in", json={"email": EMAIL, "password": "not it"})
    unknown = client.post(f"{API}/sign-in", json={"email": "no@example.com", "password": "not it"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_email_ignores_letter_case_and_is_unique(client: TestClient) -> None:
    client.post(f"{API}/register", json=ACCOUNT)
    again = client.post(f"{API}/register", json={**ACCOUNT, "email": "OWNER@Example.com"})
    assert (again.status_code, code(again)) == (403, "sign_up_closed")


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"email": "not-an-email", "password": PASSWORD}, "email"),
        ({"email": EMAIL, "password": "short"}, "password"),
        ({"email": EMAIL, "password": "x" * 129}, "password"),
        ({"email": EMAIL}, "password"),
        ({**ACCOUNT, "is_admin": True}, "is_admin"),
        ({"email": {"$ne": ""}, "password": PASSWORD}, "email"),
    ],
)
def test_invalid_registration(client: TestClient, body: dict, field: str) -> None:
    response = client.post(f"{API}/register", json=body)
    assert response.status_code == 422
    assert list(response.json()["error"]["fields"]) == [field]


def test_repeated_guesses_are_stopped(client: TestClient) -> None:
    client.post(f"{API}/register", json=ACCOUNT)
    guess = {"email": EMAIL, "password": "wrong"}
    with ThreadPoolExecutor(4) as pool:  # together, so that no guess slips past the count
        results = list(
            pool.map(lambda _: client.post(f"{API}/sign-in", json=guess).status_code, range(14))
        )
    assert sorted(results) == [401] * 10 + [429] * 4
    assert code(client.post(f"{API}/sign-in", json=ACCOUNT)) == "too_many_attempts"


@pytest.mark.parametrize("origin", [None, "https://evil.example", "null"])
def test_changes_from_other_websites_are_refused(app: FastAPI, origin: str | None) -> None:
    headers = {"Origin": origin} if origin else {}
    with TestClient(app, headers=headers) as other:
        response = other.post(f"{API}/register", json=ACCOUNT)
    assert (response.status_code, code(response)) == (403, "wrong_origin")


def test_cookie_is_protected(client: TestClient, app: FastAPI) -> None:
    response = client.post(f"{API}/register", json=ACCOUNT)
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert response.headers["cache-control"] == "no-store"

    settings: Settings = app.state.settings
    production = create_app(settings.model_copy(update={"app_env": "production"}))
    headers = {"Origin": settings.workspace_origin}
    with TestClient(production, base_url="https://api.test", headers=headers) as live:
        response = live.post(f"{API}/sign-in", json=ACCOUNT)
        assert live.get("/openapi.json").status_code == 404
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("__Host-sb_session=") and "Secure" in cookie


def test_every_other_workspace_operation_needs_sign_in(app: FastAPI, client: TestClient) -> None:
    names = ("register", "sign-in", "second", "sign-out", "forgot", "links", "options")
    public = {f"{API}/{name}" for name in names}
    public |= {f"{API}/links/look", "/api/v1/rules"}  # names no person
    public |= {"/api/v1/prices", "/api/v1/example"}  # the example is a store of the operator
    public |= {f"{API}/helper/look", f"{API}/helper/join"}
    public.add("/api/v1/search-photos/{token}")  # the secret in the link is the key
    public.add("/api/v1/mail/stop")  # the same. It can only switch emails off.
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith("/api/v1") or path in public:
            continue
        for method in operations:
            # The operator's addresses do not even admit that they exist.
            closed = 404 if path.startswith("/api/v1/operator") else 401
            assert client.request(method, path).status_code == closed, f"{method} {path} is open"
            checked += 1
    assert checked


def test_a_server_can_choose_who_joins(
    app: FastAPI, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    emails = "someone@example.com, Owner@Example.com"
    monkeypatch.setattr(app.state.settings, "allowed_emails", emails)
    refused = client.post(f"{API}/register", json={**ACCOUNT, "email": "stranger@example.com"})
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "sign_up_closed"
    welcome = client.post(f"{API}/register", json={**ACCOUNT, "email": "owner@example.com"})
    assert welcome.status_code == 201
