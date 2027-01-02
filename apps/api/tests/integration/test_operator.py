"""The operator's overview: who gets in, blocking, and the record (FR-331 to FR-334)."""

import time
from base64 import b32encode
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.operator.proof import code_at, new_secret
from tests.filled import PASSWORD, Owner, new_owner
from tests.shop import API

OP = f"{API}/operator"


@pytest.fixture
def secret(app: FastAPI) -> Iterator[str]:
    made = new_secret()
    app.state.settings.operator_account = "Boss@example.com"
    app.state.settings.operator_secret = SecretStr(made)
    yield made


@pytest.fixture
def boss(app: FastAPI, client: TestClient, secret: str) -> Owner:
    return new_owner(app, client, "boss@example.com")


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


@pytest.fixture
def inside(boss: Owner, secret: str) -> Owner:
    assert boss.post(f"{OP}/proof", {"code": code_at(secret, time.time())}).status_code == 204
    return boss


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def addresses(app: FastAPI) -> list[tuple[str, str]]:
    found = []
    for path, methods in app.openapi()["paths"].items():
        if path.startswith(OP):
            parts = {
                name: str(uuid4())
                for name in (
                    "account_id",
                    "store_id",
                    "report_id",
                    "image_id",
                    "leak_id",
                    "rule_id",
                    "review_id",
                    "plan_id",
                    "payment_id",
                    "checkout_id",
                    "server_id",
                    "order_id",
                    "turn",
                    "request_id",
                )
            }
            found += [(method.upper(), path.format(**parts)) for method in methods]
    return found


def test_for_others_it_does_not_exist(app: FastAPI, client: TestClient, boss: Owner,
                                      owner: Owner) -> None:  # fmt: skip
    unknown = owner.client.get(f"{API}/there-is-nothing")
    checked = addresses(app)
    assert len(checked) > 15
    for who in (owner.client, client):  # signed in, and signed out
        for method, path in [*checked, ("GET", f"{OP}/proof"), ("GET", OP), ("GET", f"{OP}/x")]:
            answer = who.request(method, path, json={})
            assert (answer.status_code, answer.content) == (404, unknown.content), (method, path)
    # Without the settings there is no operator at all.
    app.state.settings.operator_secret = SecretStr("")
    assert boss.client.get(f"{OP}/overview").status_code == 404


def test_the_second_proof(app: FastAPI, boss: Owner, secret: str) -> None:
    for method, path in addresses(app):
        if not path.endswith("/proof"):
            answer = boss.client.request(method, path, json={})
            assert answer.status_code == 403 and code(answer) == "proof_needed", path
    wrong = boss.post(f"{OP}/proof", {"code": "000000"})
    assert wrong.status_code == 403 and code(wrong) == "wrong_code"
    right = code_at(secret, time.time())
    assert boss.post(f"{OP}/proof", {"code": right}).status_code == 204
    assert boss.client.get(f"{OP}/overview").status_code == 200
    # Each code works once, so nobody can use one that they saw.
    other = TestClient(app, headers=dict(boss.client.headers))
    other.portal = boss.client.portal
    other.post(f"{API}/auth/sign-in", json={"email": "boss@example.com", "password": PASSWORD})
    assert other.get(f"{OP}/overview").status_code == 403  # the proof is for one device
    assert other.post(f"{OP}/proof", json={"code": right}).status_code == 403


def test_a_proof_ends(boss: Owner, inside: Owner) -> None:
    async def until() -> datetime:
        return (await boss.db["proofs"].find_one({}))["until"]

    first = boss.call(until)
    assert timedelta(minutes=28) < first - datetime.now(UTC) <= timedelta(minutes=30)
    boss.client.get(f"{OP}/overview")
    assert boss.call(until) >= first  # using it makes it last

    async def end() -> None:
        await boss.db["proofs"].update_many({}, {"$set": {"until": datetime.now(UTC)}})

    boss.call(end)
    assert boss.client.get(f"{OP}/overview").status_code == 403


def test_guessing_codes(boss: Owner) -> None:
    answers = [boss.post(f"{OP}/proof", {"code": f"{n:06}"}).status_code for n in range(12)]
    assert 429 in answers


def test_known_codes() -> None:
    """The examples of the standard (RFC 6238), with its last six digits."""
    secret = b32encode(b"12345678901234567890").decode()  # the public example of the standard
    assert [code_at(secret, at) for at in (59, 1111111109, 20000000000)] == [
        "287082", "081804", "353130",
    ]  # fmt: skip


def test_the_numbers_and_accounts(inside: Owner, owner: Owner) -> None:
    owner.add_store("Honey")
    owner.add_store("Wax", online=False)
    seen = inside.client.get(f"{OP}/overview").json()
    assert (seen["accounts"], seen["stores"], seen["online"]) == (2, 2, 1)
    assert seen["new_reports"] == 0 and "worker" in seen["parts"]
    listed = inside.client.get(f"{OP}/accounts").json()
    assert listed["total"] == 2
    amina = next(one for one in listed["accounts"] if one["email"] == owner.email)
    assert amina["stores"] == 2 and amina["blocked"] is None and amina["confirmed"] is False
    assert set(amina["use"]) == {"ai", "searches", "pictures"}
    found = inside.post(f"{OP}/accounts/search", {"text": "AMINA"}).json()
    assert [one["email"] for one in found["accounts"]] == [owner.email]
    assert inside.post(f"{OP}/accounts/search", {"text": ".*"}).json()["total"] == 0
    one = inside.client.get(f"{OP}/accounts/{owner.id}").json()
    assert len(one["store_list"]) == 2 and one["work"][0]["kind"] == "generate"


def log(inside: Owner) -> list[dict]:
    return inside.client.get(f"{OP}/log").json()["entries"]


def test_blocking_a_store(inside: Owner, owner: Owner) -> None:
    store = owner.add_store("Honey")
    path = f"{OP}/stores/{store.id}/block"
    assert inside.post(path, {"reason": ""}).status_code == 422
    assert inside.post(path, {"reason": "It sells copied bags."}).status_code == 204
    assert owner.record(store)["closed_for"] == ["operator"]
    seen = owner.client.get(f"{store.path}/deployments").json()
    assert seen["blocked"] == "It sells copied bags."
    refused = owner.post(f"{store.path}/online")
    assert code(refused) == "blocked" and "copied bags" in refused.json()["error"]["message"]
    assert inside.client.delete(path).status_code == 204
    assert owner.record(store)["closed_for"] == []
    assert owner.client.get(f"{store.path}/deployments").json()["blocked"] is None
    assert [one["action"] for one in log(inside)[:2]] == ["unblocked", "blocked"]
    assert log(inside)[1]["reason"] == "It sells copied bags."


def test_blocking_an_account(inside: Owner, owner: Owner) -> None:
    honey, wax = owner.add_store("Honey"), owner.add_store("Wax")
    inside.post(f"{OP}/stores/{wax.id}/block", {"reason": "Only this one."})
    path = f"{OP}/accounts/{owner.id}/block"
    assert inside.post(path, {"reason": "Fraud, after three reports."}).status_code == 204
    assert owner.record(honey)["closed_for"] == ["operator"]
    assert owner.client.get(f"{API}/auth/me").json()["blocked"] == "Fraud, after three reports."
    refused = owner.post(f"{API}/workspaces", {"name": "New"})
    assert refused.status_code == 403 and code(refused) == "blocked"
    assert "three reports" in refused.json()["error"]["message"]
    # They can still look, take their data along, and leave.
    assert owner.client.get(honey.path).status_code == 200
    assert owner.post(f"{API}/account/download", {"password": PASSWORD}).status_code == 200
    assert owner.post(f"{API}/account/deletion", {"password": PASSWORD}).status_code == 200
    owner.client.delete(f"{API}/account/deletion")
    assert inside.client.delete(path).status_code == 204
    assert "operator" not in owner.record(honey)["closed_for"]
    assert "operator" in owner.record(wax)["closed_for"]  # it had a block of its own
    assert owner.client.get(f"{API}/auth/me").json()["blocked"] is None


def test_nobody_blocks_themselves(inside: Owner) -> None:
    answer = inside.post(f"{OP}/accounts/{inside.id}/block", {"reason": "By mistake."})
    assert answer.status_code == 409


def test_limits(inside: Owner, owner: Owner) -> None:
    path = f"{OP}/accounts/{owner.id}/limits"
    assert inside.client.put(path, json={"ai": -1}).status_code == 422
    assert inside.client.put(path, json={"ai": 5, "stores": 9}).status_code == 200

    async def saved() -> Any:
        return (await owner.db["users"].find_one({"_id": owner.id})).get("limits")

    assert owner.call(saved) == {"ai": 5, "stores": 9}
    assert inside.client.put(path, json={}).status_code == 200
    assert not owner.call(saved)  # the normal ones again
    normal = inside.client.put(f"{OP}/settings", json={"limits": {"pictures": 7}})
    assert normal.status_code == 200 and normal.json()["limits"]["pictures"] == 7
    assert inside.client.get(f"{OP}/settings").json()["limits"]["ai"] == 30


def test_links(inside: Owner, owner: Owner) -> None:
    made = inside.post(f"{OP}/invitations", {"email": "new@example.com"})
    assert made.status_code == 201 and "/link#" in made.json()["link"]
    assert inside.post(f"{OP}/invitations", {"email": owner.email}).status_code == 409
    link = inside.post(f"{OP}/accounts/{owner.id}/link", {"kind": "password"})
    assert "/link#" in link.json()["link"]
    assert "/link#" not in str(log(inside)) and "new@example.com" not in str(log(inside))


def test_reports(inside: Owner, owner: Owner) -> None:
    store = owner.add_store("Honey")

    async def report(text: str) -> None:
        await owner.db["reports"].insert_one(
            {"_id": uuid4(), "on_store": store.id, "reason": "fraud", "text": text,
             "created_at": datetime.now(UTC), "state": "new"}
        )  # fmt: skip

    for text in ("First", "Second"):
        owner.call(report, text)
    [found] = inside.client.get(f"{OP}/reports").json()
    assert found["address"] == store.address and len(found["reports"]) == 2
    assert inside.client.get(f"{OP}/overview").json()["new_reports"] == 2
    keep = {"decision": "kept", "note": "I looked at it."}
    assert inside.post(f"{OP}/stores/{store.id}/reports", keep).status_code == 204
    assert inside.client.get(f"{OP}/reports").json() == []
    assert not owner.record(store).get("closed_for")
    owner.call(report, "Third")
    block = {"decision": "blocked", "note": "It is fraud."}
    assert inside.post(f"{OP}/stores/{store.id}/reports", block).status_code == 204
    assert owner.record(store)["closed_for"] == ["operator"]


def test_leaks(inside: Owner) -> None:
    assert inside.post(f"{OP}/leaks", {"what": "A backup was public."}).status_code == 201
    [leak] = inside.client.get(f"{OP}/leaks").json()
    assert leak["what"] == "A backup was public." and leak["found_at"]
    note = f"{OP}/leaks/{leak['id']}/notes"
    assert inside.post(note, {"text": "The Authority knows."}).status_code == 201
    assert inside.client.get(f"{OP}/leaks").json()[0]["notes"][0]["text"] == "The Authority knows."


def test_the_record_cannot_be_changed(app: FastAPI) -> None:
    methods = {
        method
        for path, found in app.openapi()["paths"].items()
        if path.startswith(f"{OP}/log")
        for method in found
    }
    assert methods == {"get"}


def test_opening_and_closing_sign_up(app: FastAPI, inside: Owner) -> None:
    at = f"{OP}/settings"
    assert inside.client.get(at).json()["sign_up"] == "closed"
    refused = inside.client.put(at, json={"sign_up": "open"})
    assert refused.status_code == 409 and code(refused) == "mail_needed"
    app.state.settings.mail_provider = "pretend"
    limits = inside.client.get(at).json()["limits"]
    opened = inside.client.put(at, json={"sign_up": "open"}).json()
    assert opened == {"limits": limits, "sign_up": "open", "closed_itself": False}
    # The limits change nothing here.
    kept = inside.client.put(at, json={"limits": {"stores": 5}}).json()
    assert kept["sign_up"] == "open" and kept["limits"]["stores"] == 5
    assert inside.client.put(at, json={"sign_up": "closed"}).json()["sign_up"] == "closed"
    entries = inside.client.get(f"{OP}/log").json()["entries"]
    changes = [one["reason"] for one in entries if one["action"] == "sign_up_changed"]
    assert changes == ["closed", "open"]
