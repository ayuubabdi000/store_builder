"""A plan payment that the operator has given back leaves the book for servers (010, FR-927)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from typing import Any

import pytest

from tests.filled import Owner
from tests.integration.test_hosting_limits import decide as set_limits
from tests.integration.test_hosting_limits import servers
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_plans import buy, offer


def give_back(inside: Owner, turn: int) -> Any:
    return inside.post(f"{OP}/servers/money/{turn}/back")


@pytest.fixture
def paid(inside: Owner, owner: Owner) -> dict[str, Any]:
    set_limits(inside)
    buy(inside, owner, offer(inside))
    [entry] = servers(inside)["entries"]
    assert entry["can_give_back"] is True
    return entry


def test_it_is_taken_out_once(inside: Owner, paid: dict[str, Any]) -> None:
    for _ in range(3):
        assert give_back(inside, paid["turn"]).status_code == 200
    seen = servers(inside)
    assert seen["money"] == {
        "came_in": 499, "spent": 0, "given_back": 499, "reserved": 0, "free": 0,
    }  # fmt: skip
    back, old = seen["entries"]
    assert (back["what"], back["amount"], back["by"]) == ("back", 499, "operator")
    assert not back["can_give_back"] and not old["can_give_back"]


def test_after_it_was_spent(inside: Owner, paid: dict[str, Any]) -> None:
    """The server stays bought. The book says that something is missing."""
    from tests.integration.test_money_for_servers import NOW, HostingData

    async def spend() -> None:
        def work(book: Any) -> None:
            book.reserve(499, "reserve:1")
            book.spend(499, "spend:1", 499)

        await HostingData(inside.db).change(NOW, "reserve:1", work)

    inside.call(spend)
    assert give_back(inside, paid["turn"]).json()["money"]["free"] == -499


def test_what_is_no_payment(inside: Owner, owner: Owner, paid: dict[str, Any]) -> None:
    give_back(inside, paid["turn"])
    for turn in (paid["turn"] + 1, 999):  # the entry that was just made, and none
        assert code(give_back(inside, turn)) == "no_payment"
    assert give_back(owner, paid["turn"]).status_code == 404
