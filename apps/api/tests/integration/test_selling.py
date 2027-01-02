"""How shoppers pay and get their products, and asking for real orders (FR-401 to FR-406)."""

import time
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.operator.proof import code_at, new_secret
from tests.filled import PASSWORD, Owner, Store, everything, new_owner
from tests.shop import API

OP = f"{API}/operator"
CONTACT = {"name": "Amina", "email": "shop@example.com", "phone": "+252612345678", "whatsapp": True}
MOBILE = {
    "kind": "mobile",
    "service": "EVC Plus",
    "number": "061 234 5678",
    "name": "Asha Ali",
    "on": True,
}
CASH = {"kind": "cash", "highest_minor": 5_000, "on": True}
WAYS: dict[str, Any] = {
    "areas": [
        {"name": "Hodan", "price_minor": 150, "time": "1 day"},
        {"name": "Karaan", "price_minor": 0, "time": ""},
    ],
    "collect": {"on": True, "place": "Bakara market", "time": "9 to 17"},
    "returns": "Send it back unused.",
    "return_days": 14,
    "pay_hours": 48,
}


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    app.state.settings.real_orders = "on"
    return new_owner(app, client, "amina@example.com")


@pytest.fixture
def honey(owner: Owner) -> Store:
    """Without a brand's picture or anything else that is made elsewhere. Nothing is set up yet."""
    store = owner.add_store("Honey")
    owner.call(clear, owner)
    return store


async def clear(owner: Owner) -> None:
    await owner.db["selling"].delete_many({})


def read(owner: Owner, store: Store) -> dict:
    answer = owner.client.get(f"{store.path}/selling")
    assert answer.status_code == 200, answer.text
    return answer.json()


def put(owner: Owner, store: Store, path: str = "", **body: Any) -> Any:
    body = {"revision": read(owner, store)["revision"], **body}
    return owner.client.put(f"{store.path}/selling{path}", json=body)


def methods(owner: Owner, store: Store, *given: dict, password: str = PASSWORD, **more: Any) -> Any:
    return put(owner, store, "/methods", methods=list(given), password=password, **more)


def ask(owner: Owner, store: Store) -> Any:
    return owner.post(f"{store.path}/selling/ask")


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def confirm(owner: Owner) -> None:
    async def change() -> None:
        now = {"$currentDate": {"confirmed_at": True}}
        await owner.db["users"].update_one({"_id": owner.id}, now)

    owner.call(change)


def complete(owner: Owner, store: Store) -> None:
    confirm(owner)
    assert owner.client.put(f"{store.path}/contact", json=CONTACT).status_code == 200
    assert put(owner, store, **WAYS).status_code == 200
    assert methods(owner, store, MOBILE, CASH).status_code == 200


def test_what_is_missing_is_named(owner: Owner, honey: Store) -> None:
    first = read(owner, honey)
    assert first["missing"] == ["email", "phone", "method", "delivery", "returns"]
    assert first["methods"] == first["areas"] == [] and first["real"] is None
    assert first["takes"] == "tests"
    assert (first["pay_hours"], first["return_days"], first["revision"]) == (48, 14, 0)
    refused = ask(owner, honey)
    assert refused.status_code == 409 and code(refused) == "selling_incomplete"
    for word in ("email", "phone", "pay", "deliver", "returns"):
        assert word in refused.json()["error"]["next_action"]
    confirm(owner)
    # A contact without a phone number is enough for publishing, but not for real orders.
    without = {**CONTACT, "phone": "", "whatsapp": False}
    assert owner.client.put(f"{honey.path}/contact", json=without).status_code == 200
    assert read(owner, honey)["missing"] == ["phone", "method", "delivery", "returns"]
    complete(owner, honey)
    assert read(owner, honey)["missing"] == []
    # What is switched off does not count.
    assert methods(owner, honey, {**MOBILE, "on": False}).status_code == 200
    nowhere = {**WAYS, "areas": [], "collect": {**WAYS["collect"], "on": False}}
    assert put(owner, honey, **nowhere).status_code == 200
    assert read(owner, honey)["missing"] == ["method", "delivery"]


def test_areas_and_returns(owner: Owner, honey: Store) -> None:
    saved = put(owner, honey, **WAYS).json()
    assert [(a["name"], a["price_minor"], a["time"]) for a in saved["areas"]] == [
        ("Hodan", 150, "1 day"),
        ("Karaan", 0, ""),
    ]
    first = saved["areas"][0]
    # An area keeps its ID, so that an open order form still fits.
    again = {**WAYS, "areas": [{**first, "price_minor": 200}, {**first, "id": str(uuid4())}]}
    twice = put(owner, honey, **again)
    assert twice.status_code == 422 and "areas" in str(twice.json()["error"]["fields"])
    again["areas"][1]["name"] = "Wadajir"
    now = put(owner, honey, **again).json()
    assert now["areas"][0]["id"] == first["id"] and now["areas"][0]["price_minor"] == 200
    assert now["areas"][1]["id"] != first["id"]
    for wrong in (
        {"areas": [{"name": f"Area {n}", "price_minor": 1, "time": ""} for n in range(21)]},
        {"areas": [{"name": "", "price_minor": 1, "time": ""}]},
        {"areas": [{"name": "Hodan", "price_minor": -1, "time": ""}]},
        {"collect": {"on": True, "place": "", "time": ""}},
        {"returns": "x" * 2001},
        {"return_days": 61},
        {"pay_hours": 5},
        {"card": "yes"},
    ):
        assert put(owner, honey, **{**WAYS, **wrong}).status_code == 422, wrong
    assert read(owner, honey)["areas"] == now["areas"]


def test_payment_details_need_the_password(app: FastAPI, owner: Owner, honey: Store) -> None:
    app.state.settings.mail_provider = "pretend"
    refused = methods(owner, honey, MOBILE, password="a wrong password")
    assert refused.status_code == 403 and code(refused) == "wrong_password"
    assert read(owner, honey)["methods"] == []
    saved = methods(owner, honey, MOBILE, CASH).json()["methods"]
    assert [one["kind"] for one in saved] == ["mobile", "cash"]
    assert saved[0]["number"] == "061 234 5678" and saved[1]["highest_minor"] == 5_000

    async def told() -> list[dict]:
        return await owner.db["messages"].find({"kind": "payment_changed"}).to_list()

    async def events() -> list[dict]:
        query = {"store_id": honey.id, "type": "selling.changed"}
        return await owner.db["events"].find(query).to_list()

    [message] = owner.call(told)
    assert message["email"] == owner.email
    [event] = owner.call(events)
    assert event["details"] == {"part": "methods"}  # and never a number
    # The same again changes nothing, so nobody is told.
    assert methods(owner, honey, *saved).status_code == 200
    assert len(owner.call(told)) == 1


@pytest.mark.parametrize(
    "wrong",
    [
        {"kind": "card"},
        {"number": ""},
        {"name": "A"},
        {"service": ""},
        {"number": "x" * 41},
        {"pin": "1234"},
        {"highest_minor": 100},
    ],
)
def test_wrong_payment_methods(owner: Owner, honey: Store, wrong: dict) -> None:
    assert methods(owner, honey, {**MOBILE, **wrong}).status_code == 422
    assert methods(owner, honey, {**CASH, "number": "0612345678"}).status_code == 422
    assert methods(owner, honey, *[CASH] * 2).status_code == 422  # cash is there once
    assert read(owner, honey)["methods"] == []


def test_two_windows(owner: Owner, honey: Store) -> None:
    assert put(owner, honey, **WAYS).status_code == 200
    late = owner.client.put(f"{honey.path}/selling", json={**WAYS, "revision": 0})
    assert late.status_code == 409 and code(late) == "selling_changed"
    late = methods(owner, honey, MOBILE, revision=0)
    assert late.status_code == 409 and code(late) == "selling_changed"
    assert read(owner, honey)["methods"] == []


def test_asking_and_ending(owner: Owner, honey: Store) -> None:
    complete(owner, honey)
    asked = ask(owner, honey)
    assert asked.status_code == 200 and asked.json()["real"]["state"] == "asked"
    assert code(ask(owner, honey)) == "already_asked"
    assert owner.record(honey)["real"]["state"] == "asked"
    assert owner.client.delete(f"{honey.path}/selling/real").status_code == 204
    assert read(owner, honey)["real"] is None
    assert ask(owner, honey).status_code == 200  # and again


def test_a_real_store_stays_complete(owner: Owner, honey: Store) -> None:
    complete(owner, honey)

    async def give() -> None:
        change = {"$set": {"real": {"state": "given"}}}
        await owner.db["stores"].update_one({"_id": honey.id}, change)

    owner.call(give)
    assert code(ask(owner, honey)) == "already_given"
    # A yes alone changes nothing for shoppers. Their version is older, and says "test".
    assert read(owner, honey)["takes"] == "tests"
    refused = methods(owner, honey, {**MOBILE, "on": False}, {**CASH, "on": False})
    assert refused.status_code == 409 and code(refused) == "selling_needed"
    nowhere = {**WAYS, "areas": [], "collect": {"on": False, "place": "", "time": ""}}
    assert code(put(owner, honey, **nowhere)) == "selling_needed"
    assert code(put(owner, honey, **{**WAYS, "returns": ""})) == "selling_needed"
    without = {**CONTACT, "phone": "", "whatsapp": False}
    kept = owner.client.put(f"{honey.path}/contact", json=without)
    assert kept.status_code == 409 and code(kept) == "phone_needed"
    assert methods(owner, honey, MOBILE).status_code == 200


def test_nobody_else(app: FastAPI, client: TestClient, owner: Owner, honey: Store) -> None:
    complete(owner, honey)
    other = new_owner(app, client, "other@example.com")
    signed_out = TestClient(app, headers={"Origin": "http://workspace.test"})
    signed_out.portal = client.portal
    for method, path, body in (
        ("GET", "", None),
        ("PUT", "", {**WAYS, "revision": 2}),
        ("PUT", "/methods", {"methods": [], "password": PASSWORD, "revision": 2}),
        ("POST", "/ask", None),
        ("DELETE", "/real", None),
    ):
        address = f"{honey.path}/selling{path}"
        assert other.client.request(method, address, json=body).status_code == 404
        assert signed_out.request(method, address, json=body).status_code == 401
    assert len(read(owner, honey)["methods"]) == 2


def test_the_operator_decides(app: FastAPI, client: TestClient, owner: Owner, honey: Store) -> None:
    secret = new_secret()
    app.state.settings.operator_account = "boss@example.com"
    app.state.settings.operator_secret = SecretStr(secret)
    boss = new_owner(app, client, "boss@example.com")
    assert boss.post(f"{OP}/proof", {"code": code_at(secret, time.time())}).status_code == 204

    def decide(decision: str, reason: str = "") -> Any:
        body = {"decision": decision, "reason": reason}
        return boss.post(f"{OP}/stores/{honey.id}/real", body)

    def state() -> dict | None:
        return read(owner, honey)["real"]

    assert boss.client.get(f"{OP}/requests").json() == {"asked": [], "given": []}
    assert code(decide("given")) == "nothing_asked"
    complete(owner, honey)
    assert ask(owner, honey).status_code == 200
    assert boss.client.get(f"{OP}/overview").json()["requests"] == 1
    [listed] = boss.client.get(f"{OP}/requests").json()["asked"]
    assert listed["store_id"] == str(honey.id) and listed["email"] == owner.email
    # The list shows no number. Looking at one store is recorded.
    assert "061 234 5678" not in str(listed) and "methods" not in listed
    seen = boss.client.get(f"{OP}/requests/{honey.id}").json()
    assert seen["methods"][0]["number"] == "061 234 5678" and seen["areas"][0]["name"] == "Hodan"
    assert seen["missing"] == [] and seen["contact"]["phone"] == CONTACT["phone"]

    # Not before there are terms, and not before real orders are switched on.
    assert code(decide("given")) == "terms_missing"
    app.state.settings.terms_version = "2027-01-01"
    app.state.settings.real_orders = "off"
    assert code(decide("given")) == "not_ready"
    app.state.settings.real_orders = "on"
    assert decide("refused").status_code == 422  # the owner has to read a reason
    assert decide("refused", "The number belongs to somebody else.").status_code == 204
    assert state() == {"state": "refused", "reason": "The number belongs to somebody else."} | {
        name: state()[name] for name in ("asked_at", "decided_at")
    }
    app.state.settings.terms_version = ""
    assert ask(owner, honey).status_code == 200
    app.state.settings.terms_version = "2027-01-01"
    assert decide("given").status_code == 204
    assert state()["state"] == "given" and state()["reason"] is None
    assert [s["store_id"] for s in boss.client.get(f"{OP}/requests").json()["given"]] == [
        str(honey.id)
    ]
    assert code(decide("refused", "Too late.")) == "nothing_asked"
    assert decide("stopped", "Several reports.").status_code == 204
    assert (state()["state"], state()["reason"]) == ("stopped", "Several reports.")
    log = [one["action"] for one in boss.client.get(f"{OP}/log").json()["entries"]]
    assert log[:4] == ["real_stopped", "real_given", "real_refused", "payment_details_seen"]


def test_what_became_incomplete_is_refused(
    app: FastAPI, client: TestClient, owner: Owner, honey: Store
) -> None:
    secret = new_secret()
    app.state.settings.operator_account = "boss@example.com"
    app.state.settings.operator_secret = SecretStr(secret)
    boss = new_owner(app, client, "boss@example.com")
    boss.post(f"{OP}/proof", {"code": code_at(secret, time.time())})
    complete(owner, honey)
    ask(owner, honey)
    assert methods(owner, honey).status_code == 200  # all of them removed while it waits
    app.state.settings.terms_version = "2027-01-01"
    answer = boss.post(f"{OP}/stores/{honey.id}/real", {"decision": "given", "reason": ""})
    assert answer.status_code == 409 and code(answer) == "selling_incomplete"


def test_download_and_other_places(owner: Owner, honey: Store) -> None:
    complete(owner, honey)
    # Payment numbers are in the record of the store, and nowhere else.
    text = owner.call(everything, owner.db)
    places = {line.split()[0] for line in text.splitlines() if "061 234 5678" in line}
    assert places == {"selling"}
