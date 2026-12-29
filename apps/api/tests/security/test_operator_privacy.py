"""Private content stays closed to the operator without a reason (FR-333)."""

import json
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.operator.proof import code_at, new_secret
from store_builder.sandbox.door import secret_of
from tests.filled import Owner, Store, fill, new_owner
from tests.integration.test_places import add
from tests.shop import API

OP = f"{API}/operator"
ROOT = "an-invented-root-secret-" + "a" * 20  # between our servers (010)
# What the examples of each collection say, and the name of the business.
PRIVATE = ("secret plan", "Zebrashop", "Hat", "Asha", "asha@", "Make the header compact")


@pytest.fixture
def boss(app: FastAPI, client: TestClient) -> Owner:
    secret = new_secret()
    app.state.settings.operator_account = "boss@example.com"
    app.state.settings.operator_secret = SecretStr(secret)
    person = new_owner(app, client, "boss@example.com")
    assert person.post(f"{OP}/proof", {"code": code_at(secret, time.time())}).status_code == 204
    return person


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


@pytest.fixture
def store(owner: Owner) -> Store:
    made = Store(uuid4(), uuid4(), "Zebrashop", "public-1234abcd")
    owner.stores.append(made)
    owner.call(fill, owner.db, owner.id, made, True)
    return made


def everything(app: FastAPI, boss: Owner, owner: Owner, store: Store) -> str:
    """All that the operator can read without a reason."""
    texts = []
    parts = {"account_id": owner.id, "store_id": store.id, "image_id": uuid4(),
             "report_id": uuid4(), "leak_id": uuid4(), "server_id": uuid4()}  # fmt: skip
    for path, methods in app.openapi()["paths"].items():
        if path.startswith(OP) and "get" in methods and "/private" not in path:
            texts.append(boss.client.get(path.format(**parts)).text)
    texts.append(boss.post(f"{OP}/accounts/search", {"text": "amina"}).text)
    assert len(texts) >= 7
    return "\n".join(texts)


def test_nothing_private_without_a_reason(
    app: FastAPI, boss: Owner, owner: Owner, store: Store
) -> None:
    text = everything(app, boss, owner, store)
    assert "amina@example.com" in text and store.address in text
    for word in PRIVATE:
        assert word not in text, word
    refused = boss.client.get(f"{OP}/stores/{store.id}/private")
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "reason_needed"


def test_with_a_reason_for_one_store_and_one_hour(
    app: FastAPI, boss: Owner, owner: Owner, store: Store
) -> None:
    other = owner.add_store("Second")
    grant = f"{OP}/stores/{store.id}/grant"
    assert boss.post(grant, {"reason": "short"}).status_code == 422
    reason = "Amina asked for help with her brief."
    given = boss.post(grant, {"reason": reason})
    assert given.status_code == 201
    ends = datetime.fromisoformat(given.json()["expires_at"]) - datetime.now(UTC)
    assert timedelta(minutes=58) < ends <= timedelta(hours=1)
    seen = boss.client.get(f"{OP}/stores/{store.id}/private")
    assert seen.status_code == 200
    for word in ("secret plan", "Hat", "Asha"):
        assert word in seen.text
    picture = seen.json()["pictures"][0]["id"]
    image = boss.client.get(f"{OP}/stores/{store.id}/private/pictures/{picture}")
    assert image.status_code == 200 and image.headers["cache-control"] == "no-store"
    assert boss.client.get(f"{OP}/stores/{other.id}/private").status_code == 403
    # Only to look: there is no way to change anything.
    paths = app.openapi()["paths"]
    assert all(set(m) == {"get"} for p, m in paths.items() if "/private" in p and OP in p)
    # The owner sees it, and nobody else does.
    [access] = owner.client.get(f"{API}/account/accesses").json()
    assert access["reason"] == reason and access["store"] == "Zebrashop"
    assert boss.client.get(f"{API}/account/accesses").json() == []

    async def later() -> None:
        await owner.db["grants"].update_many({}, {"$set": {"expires_at": datetime.now(UTC)}})

    owner.call(later)
    assert boss.client.get(f"{OP}/stores/{store.id}/private").status_code == 403


def test_no_secret_in_any_answer(app: FastAPI, boss: Owner, owner: Owner, store: Store) -> None:
    text = everything(app, boss, owner, store).lower()
    for word in ("password_hash", "argon2", "token_hash", "public_id"):
        assert word not in text


def test_the_secret_is_only_in_the_settings(app: FastAPI, boss: Owner) -> None:
    secret = app.state.settings.operator_secret.get_secret_value()

    async def saved() -> str:
        names = ("users", "sessions", "proofs", "server", "operator_log", "settings")
        found: list[Any] = [await boss.db[name].find().to_list() for name in names]
        return json.dumps(found, default=repr)

    assert secret not in boss.call(saved)


# The page "Servers" (010, FR-924, FR-925)

BY_HAND = {"name": "Second", "address": "203.0.113.20", "memory_gb": 8}
MONEY = {"id": str(uuid4()), "amount": 100, "why": "Paid by hand."}
NOW_THERE = [
    ("GET", "", None), ("POST", "", BY_HAND), ("PUT", "/limits", {"share": 50}),
    ("PUT", "/switch", {"on": True}),
]  # fmt: skip
LATER = [("POST", "/money", MONEY), ("POST", "/main/drain", {}), ("POST", "/main/use", {})]
not_yet = pytest.mark.xfail(reason="T841 is not built yet", strict=True)


@pytest.fixture
def without_proof(app: FastAPI, client: TestClient) -> Owner:
    """The right account, but only its password."""
    app.state.settings.operator_account = "boss@example.com"
    app.state.settings.operator_secret = SecretStr(new_secret())
    return new_owner(app, client, "boss@example.com")


@pytest.mark.parametrize(("method", "path", "body"), [*NOW_THERE, *LATER])
def test_servers_do_not_exist_for_others(
    client: TestClient, without_proof: Owner, owner: Owner, method: str, path: str, body: Any
) -> None:
    unknown = owner.client.get(f"{API}/there-is-nothing")
    for who in (owner.client, client):  # another owner, and somebody who is not signed in
        answer = who.request(method, f"{OP}/servers{path}", json=body)
        assert (answer.status_code, answer.content) == (404, unknown.content)
    assert owner.call(servers_and_money, owner.db) == ([], [], [])


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [*NOW_THERE, *LATER],
)
def test_servers_need_the_second_proof(
    without_proof: Owner, method: str, path: str, body: Any
) -> None:
    answer = without_proof.client.request(method, f"{OP}/servers{path}", json=body)
    assert answer.status_code == 403 and answer.json()["error"]["code"] == "proof_needed"
    assert without_proof.call(servers_and_money, without_proof.db) == ([], [], [])


async def servers_and_money(db: Any) -> tuple[list[Any], ...]:
    names = ("servers", "server_money", "hosting_limits")
    return tuple([await db[name].find().to_list() for name in names])


@not_yet
def test_servers_say_nothing_about_stores_and_no_secret(
    app: FastAPI, boss: Owner, owner: Owner, store: Store
) -> None:
    server = boss.call(a_store_on_a_server, boss.db, store.id, owner.id)
    settings = app.state.settings
    settings.hosting_secret = settings.hostinger_token = SecretStr(ROOT)
    try:
        text = boss.client.get(f"{OP}/servers").text
    finally:
        settings.hosting_secret = settings.hostinger_token = SecretStr("")
    assert "Second" in text and "amina@example.com" in text  # who waits
    # How many stores are there, but not which ones.
    for word in (*PRIVATE, str(store.id), store.address, "public-1234abcd"):
        assert word not in text, word
    for word in (ROOT, secret_of(ROOT, str(server)), "RUNNER_SECRET", "script"):
        assert word not in text


async def a_store_on_a_server(db: Any, store_id: Any, account_id: Any) -> Any:
    server, now = await add(db, name="Second", used=1), datetime.now(UTC)
    place = {"_id": store_id, "server_id": server, "state": "used", "at": now}
    await db["places"].insert_one(place)
    await db["waiting_owners"].insert_one({"_id": account_id, "at": now, "paid": False})
    return server
