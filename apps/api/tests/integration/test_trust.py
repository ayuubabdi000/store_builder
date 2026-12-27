"""The owner's contact, the terms, and stores without a contact (FR-320 to FR-323, FR-340)."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import LeavingData
from tests.filled import PASSWORD, Owner, Store, new_owner
from tests.integration.test_deployments import created, deploy
from tests.shop import API, CONTACT, Shop

TERMS = "2026-12-27"


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def change(owner: Owner, store: Store, update: dict) -> None:
    async def go() -> None:
        await owner.db["stores"].update_one({"_id": store.id}, update)

    owner.call(go)


def test_publishing_needs_a_contact(shop: Shop) -> None:
    version = created(shop)

    async def forget() -> None:
        await shop.db["stores"].update_many({}, {"$unset": {"contact": 1}})

    shop.call(forget)
    refused = deploy(shop, version)
    assert refused.status_code == 409 and code(refused) == "contact_missing"
    assert shop.client.put(f"{shop.path}/contact", json=CONTACT).status_code == 200
    assert deploy(shop, version).status_code == 202


def test_the_contact(owner: Owner, app: FastAPI, client: TestClient) -> None:
    store = owner.add_store("Honey")
    path = f"{store.path}/contact"
    assert owner.client.get(path).json() == {"contact": None, "due": None}
    given = {"name": "  Amina   Yusuf ", "email": "Shop@Example.com", "phone": "+252 61 234-5678",
             "whatsapp": True}  # fmt: skip
    saved = owner.client.put(path, json=given)
    assert saved.status_code == 200, saved.text
    clean = {"name": "Amina Yusuf", "email": "shop@example.com", "phone": "+252612345678",
             "whatsapp": True}  # fmt: skip
    assert saved.json()["contact"] == clean == owner.client.get(path).json()["contact"]
    # A number is the owner's choice, and WhatsApp needs one.
    less = {"name": "Amina", "email": "shop@example.com", "phone": "", "whatsapp": True}
    assert owner.client.put(path, json=less).json()["contact"]["whatsapp"] is False
    stranger = new_owner(app, client, "stranger@example.com")
    assert stranger.client.get(path).status_code == 404
    assert stranger.client.put(path, json=given).status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [("name", "A"), ("name", "x" * 81), ("email", "nobody"), ("phone", "0612345"),
     ("phone", "+1"), ("phone", "+25261234567890123"), ("phone", "call me")],
)  # fmt: skip
def test_wrong_details(owner: Owner, field: str, value: str) -> None:
    store = owner.add_store("Honey")
    body = {"name": "Amina", "email": "a@example.com", "phone": "", "whatsapp": False}
    refused = owner.client.put(f"{store.path}/contact", json={**body, field: value})
    assert refused.status_code == 422 and field in refused.json()["error"]["fields"]


def test_stores_from_before_get_thirty_days(owner: Owner) -> None:
    now = datetime.now(UTC)
    late, early, done, draft = (
        owner.add_store("Late"),
        owner.add_store("Early"),
        owner.add_store("Done"),
        owner.add_store("Draft", online=False),
    )
    owner.client.put(f"{done.path}/contact", json=CONTACT)
    for store in (late, done, draft):
        change(owner, store, {"$set": {"contact_due": now - timedelta(minutes=1)}})
    change(owner, early, {"$set": {"contact_due": now + timedelta(days=1)}})
    assert owner.client.get(f"{early.path}/contact").json()["due"]
    owner.call(LeavingData(owner.db).close_without_contact, now)
    assert owner.record(late)["closed_for"] == ["contact"]
    for store in (early, done, draft):
        assert not owner.record(store).get("closed_for"), store.name
    refused = owner.post(f"{late.path}/online")
    assert refused.status_code == 409 and code(refused) == "contact_missing"
    # Filling it in opens the store again.
    opened = owner.client.put(f"{late.path}/contact", json=CONTACT)
    assert opened.status_code == 200 and opened.json()["due"] is None
    assert owner.record(late)["closed_for"] == []


def test_other_reasons_stay(owner: Owner) -> None:
    store = owner.add_store("Honey")
    change(owner, store, {"$set": {"closed_for": ["owner", "contact"]}})
    owner.client.put(f"{store.path}/contact", json=CONTACT)
    assert owner.record(store)["closed_for"] == ["owner"]


def test_no_place_is_free(app: FastAPI, client: TestClient, owner: Owner) -> None:
    app.state.settings.deployment_provider = "server"
    others = new_owner(app, client, "others@example.com")
    store = owner.add_store("Honey")
    change(owner, store, {"$set": {"closed_for": ["contact"]}})
    for number in range(6):
        others.add_store(f"Full{number}")
    assert owner.client.put(f"{store.path}/contact", json=CONTACT).status_code == 200
    # Nothing is lost: it waits, and the owner can put it back later.
    assert owner.record(store)["closed_for"] == ["owner"] and owner.record(store)["contact"]


def in_force(app: FastAPI) -> None:
    app.state.settings.terms_version = TERMS


def test_new_owners_agree(app: FastAPI, client: TestClient) -> None:
    in_force(app)
    body = {"email": "new@example.com", "password": PASSWORD}
    register = f"{API}/auth/register"
    for wrong in ({}, {"terms": "2020-01-01", "adult": True}, {"terms": TERMS, "adult": False}):
        refused = client.post(register, json={**body, **wrong})
        assert refused.status_code == 409 and code(refused) == "terms_needed"
    made = client.post(register, json={**body, "terms": TERMS, "adult": True})
    assert made.status_code == 201
    assert client.get(f"{API}/auth/me").json()["terms_needed"] is False


def test_present_owners_agree_once(app: FastAPI, owner: Owner) -> None:
    store = owner.add_store("Honey")
    assert owner.client.get(f"{API}/auth/me").json()["terms_needed"] is False  # none are in force
    in_force(app)
    assert owner.client.get(f"{API}/auth/me").json()["terms_needed"] is True
    assert owner.client.get(store.path).status_code == 200  # looking is always possible
    refused = owner.post(f"{store.path}/offline")
    assert refused.status_code == 409 and code(refused) == "terms_needed"
    # Whoever does not agree can still leave, and take everything along.
    assert owner.post(f"{API}/account/download", {"password": PASSWORD}).status_code == 200
    assert owner.post(f"{API}/account/deletion", {"password": PASSWORD}).status_code == 200
    assert owner.client.delete(f"{API}/account/deletion").status_code == 200
    assert owner.client.patch(f"{API}/account", json={"language": "so"}).status_code == 200
    wrong = owner.post(f"{API}/account/terms", {"version": "x", "adult": True})
    assert wrong.status_code == 409
    assert owner.post(f"{API}/account/terms", {"version": TERMS, "adult": False}).status_code == 422
    for _ in range(2):
        agreed = owner.post(f"{API}/account/terms", {"version": TERMS, "adult": True})
        assert agreed.status_code == 204
    assert owner.post(f"{store.path}/offline").status_code == 200

    async def terms() -> Any:
        return (await owner.db["users"].find_one({"_id": owner.id}))["terms"]

    [one] = owner.call(terms)  # the same version is kept once, with its time
    assert one["version"] == TERMS and one["agreed_at"]
    app.state.settings.terms_version = "2027-06-01"
    assert owner.client.get(f"{API}/auth/me").json()["terms_needed"] is True
    owner.post(f"{API}/account/terms", {"version": "2027-06-01", "adult": True})
    assert [one["version"] for one in owner.call(terms)] == [TERMS, "2027-06-01"]
    assert owner.client.post(f"{API}/auth/sign-out").status_code == 204


def test_the_options_name_the_terms(app: FastAPI, client: TestClient) -> None:
    assert client.get(f"{API}/auth/options").json()["terms"] is None
    in_force(app)
    assert client.get(f"{API}/auth/options").json()["terms"] == TERMS
