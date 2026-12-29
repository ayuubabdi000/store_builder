from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import AccountData, Database

API = "/api/v1"
PASSWORD = "a long test password"
COMPLETE = {
    "description": "Hand-poured candles made from local beeswax.",
    "category": "Candles",
    "target_customers": "People who like natural homes",
}


def sign_up(client: TestClient, email: str) -> None:
    body = {"email": email, "password": PASSWORD}
    assert client.post(f"{API}/auth/register", json=body).status_code == 201


@pytest.fixture
def owner(client: TestClient) -> TestClient:
    sign_up(client, "owner@example.com")
    return client


@pytest.fixture
def stranger(app: FastAPI, owner: TestClient) -> Iterator[TestClient]:
    # Shares the running application and its event loop, and has its own cookies.
    other = TestClient(app, headers={"Origin": owner.headers["Origin"]})
    other.portal = owner.portal
    sign_up(other, "stranger@example.com")
    yield other


def create(client: TestClient, name: str = "Candle shop") -> str:
    response = client.post(f"{API}/workspaces", json={"name": name})
    assert response.status_code == 201
    return f"{API}/workspaces/{response.json()['id']}"


def test_workspace_appears_only_in_its_owners_list(owner: TestClient, stranger: TestClient) -> None:
    create(owner, "First")
    create(owner, "  Second   shop ")
    listed = owner.get(f"{API}/workspaces").json()
    assert [item["name"] for item in listed] == ["Second shop", "First"]
    assert listed[0]["store_status"] == "draft"
    assert listed[0]["brief_submitted"] is False
    assert stranger.get(f"{API}/workspaces").json() == []


def test_every_workspace_operation_refuses_a_stranger(
    app: FastAPI, owner: TestClient, stranger: TestClient
) -> None:
    workspace_id = create(owner).rsplit("/", 1)[1]
    owner.put(f"{API}/workspaces/{workspace_id}/brief", json=COMPLETE)
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if "{workspace_id}" not in path:
            continue
        for method in operations:
            address = path.replace("{workspace_id}", workspace_id)
            body = COMPLETE if method in ("put", "post", "patch") else None
            response = stranger.request(method, address, json=body)
            missing = stranger.request(method, path.replace("{workspace_id}", str(uuid4())))
            assert response.status_code == 404, f"{method} {path} is open"
            assert missing.status_code in (404, 422)
            checked += 1
    assert checked >= 4
    brief = owner.get(f"{API}/workspaces/{workspace_id}/brief").json()
    assert brief["description"] == COMPLETE["description"]
    assert brief["submitted_at"] is None


@pytest.mark.parametrize("name", ["", "   ", "\x00", "x" * 81, None, 5])
def test_invalid_workspace_name(owner: TestClient, name: object) -> None:
    response = owner.post(f"{API}/workspaces", json={"name": name})
    assert response.status_code == 422
    assert list(response.json()["error"]["fields"]) == ["name"]


def test_malformed_address_is_not_found(owner: TestClient) -> None:
    assert owner.get(f"{API}/workspaces/not-an-id").status_code == 404


async def test_workspace_is_saved_completely_or_not_at_all(app_db: Database) -> None:
    owner_id, workspace_id = uuid4(), uuid4()
    with pytest.raises(Exception, match="validation"):
        await AccountData(app_db).create_workspace(
            {"_id": workspace_id, "owner_id": owner_id, "name": "x", "created_at": None},
            {},
            {},
        )
    assert await app_db["workspaces"].count_documents({}) == 0
    good = {"_id": workspace_id, "owner_id": owner_id, "name": "x", "created_at": datetime.now(UTC)}
    with pytest.raises(Exception, match="validation"):
        await AccountData(app_db).create_workspace(good, {"_id": uuid4()}, {})
    assert await app_db["workspaces"].count_documents({}) == 0


def test_all_six_fields_are_saved_and_kept_after_signing_in_again(owner: TestClient) -> None:
    brief = f"{create(owner)}/brief"
    full = {**COMPLETE, "business_name": "Glow", "style": "Warm, simple", "currency": "GBP"}
    assert owner.put(brief, json=full).status_code == 200
    owner.post(f"{API}/auth/sign-out")
    assert owner.get(brief).status_code == 401
    owner.post(f"{API}/auth/sign-in", json={"email": "owner@example.com", "password": PASSWORD})
    saved = owner.get(brief).json()
    assert {key: saved[key] for key in full} == full


def test_what_is_there_without_the_optional_fields(owner: TestClient) -> None:
    workspace = create(owner)
    owner.put(f"{workspace}/brief", json=COMPLETE)
    submitted = owner.post(f"{workspace}/brief/submit")
    assert submitted.status_code == 200
    assert submitted.json()["submitted_at"]
    assert submitted.json()["currency"] == "USD"
    assert owner.post(f"{workspace}/brief/submit").json() == submitted.json()
    assert owner.get(f"{API}/workspaces").json()[0]["brief_submitted"] is True


def test_an_empty_brief_names_the_missing_field(owner: TestClient) -> None:
    brief = f"{create(owner)}/brief"
    response = owner.post(f"{brief}/submit")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "brief_incomplete"
    assert error["work_saved"] is True
    assert list(error["fields"]) == ["description"]
    assert owner.get(brief).json()["submitted_at"] is None


@pytest.mark.parametrize("field", ["category", "target_customers"])
def test_other_fields_can_be_empty(owner: TestClient, field: str) -> None:
    """The AI works them out (009, FR-801)."""
    brief = f"{create(owner)}/brief"
    owner.put(brief, json={**COMPLETE, field: "   "})
    assert owner.post(f"{brief}/submit").status_code == 200


def test_description_length_limits(owner: TestClient) -> None:
    brief = f"{create(owner)}/brief"
    for length, status in ((19, 422), (20, 200), (2000, 200)):
        owner.put(brief, json={**COMPLETE, "description": "x" * length})
        assert owner.post(f"{brief}/submit").status_code == status


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("description", "x" * 2001),
        ("category", "x" * 61),
        ("target_customers", "x" * 301),
        ("business_name", "x" * 81),
        ("style", "x" * 301),
        ("currency", "XXX"),
        ("store_id", str(uuid4())),
    ],
)
def test_invalid_fields_are_named_and_nothing_is_saved(
    owner: TestClient, field: str, value: str
) -> None:
    brief = f"{create(owner)}/brief"
    owner.put(brief, json=COMPLETE)
    response = owner.put(brief, json={**COMPLETE, field: value})
    assert response.status_code == 422
    assert list(response.json()["error"]["fields"]) == [field]
    assert owner.get(brief).json()["description"] == COMPLETE["description"]


def test_changing_a_submitted_brief_needs_a_new_submission(owner: TestClient) -> None:
    brief = f"{create(owner)}/brief"
    owner.put(brief, json=COMPLETE)
    owner.post(f"{brief}/submit")
    assert owner.put(brief, json=COMPLETE).json()["submitted_at"]  # nothing changed
    changed = owner.put(brief, json={**COMPLETE, "category": "Soap"})
    assert changed.json()["submitted_at"] is None


def test_html_and_line_breaks_are_kept_as_plain_text(owner: TestClient) -> None:
    brief = f"{create(owner)}/brief"
    text = "<script>alert(1)</script>\r\nSecond line\x07"
    saved = owner.put(brief, json={**COMPLETE, "description": text}).json()
    assert saved["description"] == "<script>alert(1)</script>\nSecond line"
