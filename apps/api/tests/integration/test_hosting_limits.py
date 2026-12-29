"""What the owner of Store Builder decides about servers (010, FR-928, FR-930)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from typing import Any

import pytest
from fastapi import FastAPI

from store_builder.hosting.limits import NEEDED
from tests.filled import Owner
from tests.integration.test_operator import OP, boss, code, inside, owner, secret

ALL: dict[str, Any] = {
    "share": 50,
    "tax": 5,
    "highest_price": 2_500,
    "highest_month": 5_000,
    "allowed": [{"item_id": "example-kvm2-usd-1m", "data_center_id": 19, "template_id": 1130}],
    "most_places": 6,
}


@pytest.fixture
def provider(app: FastAPI) -> Any:
    app.state.settings.hosting_provider = "pretend"
    yield
    app.state.settings.hosting_provider = "off"


def servers(inside: Owner) -> dict[str, Any]:
    answer = inside.client.get(f"{OP}/servers")
    assert answer.status_code == 200, answer.text
    found: dict[str, Any] = answer.json()
    return found


def decide(inside: Owner, **changes: Any) -> Any:
    return inside.client.put(f"{OP}/servers/limits", json={**ALL, **changes})


def switch(inside: Owner, on: bool = True) -> Any:
    return inside.client.put(f"{OP}/servers/switch", json={"on": on})


def test_nothing_is_decided_by_itself(inside: Owner) -> None:
    seen = servers(inside)
    assert seen["on"] is False and seen["missing"] == list(NEEDED)
    assert seen["limits"] == {**dict.fromkeys(ALL), "grace_days": 14}  # BD-EXP-001
    assert seen["money"] == {"free": 0, "reserved": 0} and seen["entries"] == []


@pytest.mark.parametrize("name", NEEDED)
def test_each_decision_is_needed(provider: None, inside: Owner, name: str) -> None:
    assert decide(inside, **{name: None}).status_code == 200
    refused = switch(inside)
    assert refused.status_code == 409 and code(refused) == "decisions_missing"
    assert name in refused.json()["error"]["next_action"]
    assert servers(inside)["on"] is False


def test_on_and_off(provider: None, inside: Owner) -> None:
    assert decide(inside).status_code == 200 and servers(inside)["on"] is False
    assert switch(inside).json()["on"] is True
    # Taking a decision back switches buying off, and giving it again does not switch it on.
    assert decide(inside, share=None).json()["on"] is False
    assert decide(inside).json()["on"] is False
    assert switch(inside).json()["on"] is True
    assert switch(inside, on=False).json()["on"] is False


def test_without_a_provider_it_stays_off(inside: Owner) -> None:
    decide(inside)
    assert code(switch(inside)) == "hosting_off"
    assert switch(inside, on=False).status_code == 200


@pytest.mark.parametrize(
    "wrong",
    [
        {"share": 0}, {"share": 101}, {"share": 50.5}, {"tax": -1}, {"highest_price": 0},
        {"highest_price": 5_001}, {"most_places": 51}, {"grace_days": 61}, {"more": 1},
        {"allowed": [{"item_id": "a b", "data_center_id": 1, "template_id": 1}]},
    ],
)  # fmt: skip
def test_what_makes_no_sense(inside: Owner, wrong: dict[str, Any]) -> None:
    assert decide(inside, **wrong).status_code == 422
    assert servers(inside)["missing"] == list(NEEDED)


def test_another_grace_period(inside: Owner) -> None:
    assert decide(inside, grace_days=3).json()["limits"]["grace_days"] == 3


def test_nobody_else(inside: Owner, owner: Owner) -> None:
    for call in (
        owner.client.get(f"{OP}/servers"),
        owner.client.put(f"{OP}/servers/limits", json=ALL),
        owner.client.put(f"{OP}/servers/switch", json={"on": True}),
    ):
        assert call.status_code == 404
