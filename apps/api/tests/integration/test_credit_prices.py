"""The operator's prices, gifts, and the warning about costs (008, FR-711 to FR-713, NFR-702)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import CreditData
from store_builder.credits.prices import FIRST
from tests.crediting import begin, end, give_plan, left, switch_on
from tests.filled import Owner, new_owner
from tests.integration.test_helpers import join
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.shop import API, Shop

MINE = f"{API}/account/credits"
WEEK = timedelta(days=7)
WRITING = {"calls": 2, "input_tokens": 30_000, "output_tokens": 0}


@pytest.fixture(autouse=True)
def limits(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits = "on"
    yield
    app.state.settings.owner_limits = "off"


@pytest.fixture
def paid(owner: Owner) -> Owner:
    """An owner with a running plan and 300 credits, after the day."""
    owner.call(switch_on, owner.db)
    owner.call(give_plan, owner.db, owner.id)
    return owner


def save(boss: Owner, **new: int) -> Any:
    now = boss.client.get(f"{OP}/prices").json()
    told = now["next"]["credits"] if now["next"] else now["now"]
    return boss.client.put(f"{OP}/prices", json={"credits": {**told, **new}})


def costs(owner: Owner, days: float = 0) -> dict[str, int]:
    found = owner.call(CreditData(owner.db).prices, datetime.now(UTC) + timedelta(days=days))
    assert found is not None
    return dict(found)


def account(boss: Owner, owner: Owner) -> dict:
    return boss.client.get(f"{OP}/accounts/{owner.id}").json()


def give(boss: Owner, owner: Owner, amount: Any, why: str = "Sorry for the trouble.") -> Any:
    turn = account(boss, owner)["credits"]["turn"]
    return boss.post(f"{OP}/accounts/{owner.id}/credits", {"amount": amount, "why": why,
                                                           "turn": turn})  # fmt: skip


# Prices


def test_cheaper_at_once_and_dearer_in_a_week(inside: Owner, paid: Owner) -> None:
    said = save(inside, edit_store=20, create_store=10)
    assert said.status_code == 200, said.text
    found = said.json()
    assert found["now"]["create_store"] == 10 and found["now"]["edit_store"] == 12
    assert found["next"]["credits"]["edit_store"] == 20
    begins = datetime.fromisoformat(found["next"]["begins"])
    assert abs(begins - datetime.now(UTC) - WEEK) < timedelta(minutes=1)
    assert costs(paid)["edit_store"] == 12 and costs(paid)["create_store"] == 10
    assert costs(paid, 6.99)["edit_store"] == 12 and costs(paid, 7.01)["edit_store"] == 20
    assert costs(paid, 7.01)["create_store"] == 10

    # Owners read both, and the note names the day.
    seen = paid.client.get(MINE).json()
    assert seen["prices"]["edit_store"] == 12
    assert seen["next_prices"] == {"begins": found["next"]["begins"], "credits": {"edit_store": 20}}
    note = paid.client.get(f"{API}/notes").json()["dearer"]
    assert note == {"begins": found["next"]["begins"]}
    assert "prices_changed" in inside.client.get(f"{OP}/log").text


def test_a_told_price_can_be_corrected(inside: Owner, paid: Owner) -> None:
    first = save(inside, edit_store=20).json()["next"]
    # Less than was told keeps the day. Owners do not have to be told again.
    second = save(inside, edit_store=18).json()["next"]
    assert second == {"begins": first["begins"], "credits": {**first["credits"], "edit_store": 18}}
    # More than was told begins a new week.
    third = save(inside, edit_store=25).json()["next"]
    assert third["begins"] > first["begins"] and third["credits"]["edit_store"] == 25
    # Something else that becomes dearer does too.
    fourth = save(inside, create_image=2).json()["next"]
    assert fourth["begins"] > third["begins"]
    # Taken back: nothing becomes dearer, and nobody reads about it any more.
    assert save(inside, edit_store=12, create_image=1).json()["next"] is None
    assert costs(paid, 30)["edit_store"] == 12
    assert paid.client.get(f"{API}/notes").json()["dearer"] is None


def test_before_the_day_prices_count_at_once(inside: Owner, owner: Owner) -> None:
    """Nobody pays them yet, so nobody has to be told."""
    found = save(inside, edit_store=20).json()
    assert found["now"]["edit_store"] == 20 and found["next"] is None
    assert owner.client.get(f"{API}/notes").json()["dearer"] is None


def test_the_day_is_set_and_not_there_yet(inside: Owner, owner: Owner) -> None:
    """Owners know the prices already, so a higher one needs its week."""
    owner.call(switch_on, owner.db, datetime.now(UTC) + timedelta(days=20))
    found = save(inside, edit_store=20).json()
    assert found["now"]["edit_store"] == 12 and found["next"]["credits"]["edit_store"] == 20


def test_the_same_again_changes_nothing(inside: Owner, paid: Owner) -> None:
    first = save(inside, edit_store=20).json()
    assert save(inside).json() == first

    async def count() -> int:
        return await paid.db["prices"].count_documents({})

    assert paid.call(count) == 1


def test_the_new_price_is_charged(inside: Owner, paid: Owner) -> None:
    save(inside, edit_store=10)
    paid.call(begin, paid.db, paid.id, "edit_store", 10)
    assert paid.call(left, paid.db, paid.id) == 290


@pytest.mark.parametrize(
    "wrong", [{"edit_store": -1}, {"edit_store": 1_001}, {"edit_store": 1.5}, {"publish_store": 1},
              {"something": 1}, {"edit_store": None}],
)  # fmt: skip
def test_wrong_prices(inside: Owner, wrong: dict) -> None:
    assert (
        inside.client.put(f"{OP}/prices", json={"credits": {**FIRST, **wrong}}).status_code == 422
    )


def test_every_kind_needs_its_price(inside: Owner) -> None:
    some = {name: price for name, price in FIRST.items() if name != "edit_store"}
    assert inside.client.put(f"{OP}/prices", json={"credits": some}).status_code == 422


# Giving and removing


def test_giving(inside: Owner, paid: Owner) -> None:
    assert give(inside, paid, 50).status_code == 204
    seen = paid.client.get(MINE).json()
    assert seen["left"] == 350 and seen["changes"][0]["why"] == "Sorry for the trouble."
    assert (seen["changes"][0]["what"], seen["changes"][0]["amount"]) == ("given", 50)
    [purse] = seen["others"]
    assert purse["kind"] == "given"
    lasts = datetime.fromisoformat(purse["until"]) - datetime.now(UTC)
    assert timedelta(days=364) < lasts < timedelta(days=367)
    shown = account(inside, paid)["credits"]
    assert shown["left"] == 350 and shown["changes"][0]["why"] == "Sorry for the trouble."
    log = inside.client.get(f"{OP}/log").text
    assert "credits_given" in log and "Sorry for the trouble." in log


def test_removing(inside: Owner, paid: Owner) -> None:
    refused = give(inside, paid, -301, "By mistake")
    assert refused.status_code == 409 and code(refused) == "not_so_many"
    assert give(inside, paid, -300, "By mistake").status_code == 204
    assert paid.client.get(MINE).json()["left"] == 0
    assert paid.client.get(MINE).json()["changes"][0]["what"] == "removed"


@pytest.mark.parametrize("amount", [0, 100_001, -100_001, 1.5, None])
def test_wrong_gifts(inside: Owner, paid: Owner, amount: Any) -> None:
    assert give(inside, paid, amount).status_code == 422
    assert give(inside, paid, 5, "").status_code == 422
    assert paid.client.get(MINE).json()["left"] == 300


def test_pressed_twice_gives_once(inside: Owner, paid: Owner) -> None:
    """What the operator saw on the page has changed after the first time."""
    turn = account(inside, paid)["credits"]["turn"]
    body = {"amount": 50, "why": "Sorry.", "turn": turn}
    path = f"{OP}/accounts/{paid.id}/credits"
    assert inside.post(path, body).status_code == 204
    again = inside.post(path, body)
    assert again.status_code == 409 and code(again) == "credits_changed"
    assert paid.client.get(MINE).json()["left"] == 350


def test_a_gift_without_a_plan_waits(inside: Owner, owner: Owner) -> None:
    owner.call(switch_on, owner.db)
    assert give(inside, owner, 50).status_code == 204
    seen = owner.client.get(MINE).json()
    assert seen["left"] == 50 and seen["runs"] is False


def test_who_gets_no_gift(inside: Owner, owner: Owner) -> None:
    body = {"amount": 5, "why": "A test", "turn": 0}
    assert inside.post(f"{OP}/accounts/{uuid4()}/credits", body).status_code == 404
    assert code(inside.post(f"{OP}/accounts/{inside.id}/credits", body)) == "yourself"


# The warning


def charge(boss: Owner, **more: int) -> None:
    """A dollar for a million tokens, so a change with 30,000 costs 3 cents."""
    each = {"input": 1_000_000, "output": 1_000_000, "search": 0, "picture": 0, **more}
    assert boss.client.put(f"{OP}/provider-costs", json=each).status_code == 200


def work(owner: Owner, kind: str, price: int, tokens: int, how: str = "succeeded") -> None:
    async def go() -> None:
        store, job = await begin(owner.db, owner.id, kind, price)
        used = {"calls": 1, "input_tokens": tokens}
        await end(owner.db, store, job, how, used)

    owner.call(go)


def dear(boss: Owner) -> list[dict]:
    found: list[dict] = boss.client.get(f"{OP}/overview").json()["dear"]
    return found


def test_the_warning_names_the_kind(inside: Owner, paid: Owner) -> None:
    charge(inside)
    work(paid, "edit_store", 12, 36_000)  # 3.6 cents of 12: exactly 30 percent
    work(paid, "create_brand", 3, 1_000)
    assert dear(inside) == []
    work(paid, "edit_store", 12, 36_100)
    assert dear(inside) == [{"kind": "edit_store", "percent": 30}]
    # Failed work costs something too, and brings in nothing.
    work(paid, "edit_store", 12, 36_000, "failed")
    assert dear(inside) == [{"kind": "edit_store", "percent": 45}]
    kinds = {one["kind"]: one for one in inside.client.get(f"{OP}/earnings").json()["kinds"]}
    assert kinds["edit_store"]["percent"] == 45 and kinds["edit_store"]["dear"] is True
    assert kinds["create_brand"]["percent"] == 3 and kinds["create_brand"]["dear"] is False


def test_own_work_of_the_operator_is_no_warning(inside: Owner, paid: Owner) -> None:
    """It brings in nothing, and that is no mistake of a price."""
    charge(inside)
    from store_builder.core.database import StoreData
    from store_builder.jobs.queue import enqueue

    async def own() -> None:
        store = StoreData(inside.db, uuid4())
        job = await enqueue(store, "edit_store", 1, inside.id)
        await end(inside.db, store, job, "succeeded", {"calls": 1, "input_tokens": 900_000})

    inside.call(own)
    assert dear(inside) == []
    work(paid, "edit_store", 12, 1_000)
    assert dear(inside) == []


def test_earnings_use_the_prices_of_now(inside: Owner, paid: Owner) -> None:
    save(inside, edit_store=6)
    work(paid, "edit_store", 6, 1_000)
    [one] = inside.client.get(f"{OP}/earnings").json()["kinds"]
    assert (one["price"], one["credits"], one["brings"]) == (6, 6, 60_000)


# Who sees what (NFR-702)


def has_value(text: str, number: int) -> bool:
    """As a number or a word, and not as a part of a random ID or of a time."""
    return re.search(rf"(?<![\w.-]){number}(?![\w.:-])", text) is not None


def everything(client: TestClient, addresses: list[str]) -> str:
    return " ".join(client.get(one).text for one in addresses)


def test_nobody_else_learns_costs_or_credits(app: FastAPI, client: TestClient, shop: Shop,
                                             inside: Owner) -> None:  # fmt: skip
    """No owner and no helper gets a cost, and nobody gets what somebody else has left."""

    async def ready() -> None:
        user = await shop.db["users"].find_one({"email": "owner@example.com"})
        await switch_on(shop.db)
        await give_plan(shop.db, user["_id"], credits=237)

    shop.call(ready)
    charge(inside, input=7_654_321)
    helper = join(app, shop, products=True)
    other = new_owner(app, client, "other@example.com")
    general = [f"{API}/account", MINE, f"{API}/account/plan", f"{API}/notes", f"{API}/workspaces"]
    here = [f"{shop.path}{one}" for one in ("", "/prices", "/jobs", "/products", "/steps")]
    mine = everything(shop.client, general + here)
    assert has_value(mine, 237)
    for text in (mine, everything(helper, general + here), everything(other.client, general)):
        for secret_word in ("7654321", "provider", "percent", '"cost"', "brings"):
            assert secret_word not in text
    assert not has_value(everything(helper, general + here), 237)
    assert not has_value(everything(other.client, general + here), 237)
    for person in (shop.client, helper, other.client):
        for path in ("prices", "earnings", "credits", f"accounts/{other.id}"):
            assert person.get(f"{OP}/{path}").status_code == 404
        body = {"amount": 5, "why": "For me", "turn": 0}
        assert person.post(f"{OP}/accounts/{other.id}/credits", json=body).status_code == 404
