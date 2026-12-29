"""Credits belong to the person: in the download, and gone with the account (008, FR-718)."""

# ruff: noqa: F401 (the fixtures come from other tests)

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import CheckoutData, CreditData
from tests.crediting import begin, end, give_plan, switch_on
from tests.filled import PASSWORD, Owner, new_owner
from tests.integration.test_deleting import pass_time
from tests.integration.test_export import get
from tests.shop import API

OF_ACCOUNT = ("credits", "credit_changes", "credit_months", "credit_payments", "credit_checkouts")
NAMES = 105  # more than one page of the list


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


def fill(person: Owner, reference: str) -> None:
    """Something in every collection that belongs to an account."""
    now = datetime.now(UTC)

    async def go() -> None:
        db, data = person.db, CreditData(person.db)
        await switch_on(db)
        await give_plan(db, person.id)
        for number in range(NAMES):
            key = f"{person.id}:{number}"
            await data.change(person.id, now, key, lambda b, k=key: b.remove(1, k, why="Test"))
        month = {"account_id": person.id, "amount": 300, "begins": now + timedelta(days=30)}
        ends = now + timedelta(days=60)
        await db["credit_months"].insert_one(
            {"_id": f"{person.id}:1", **month, "ends": ends, "opened": False}
        )
        sold = {"account_id": person.id, "credits": 500, "price_minor": 500, "currency": "USD"}
        await db["credit_payments"].insert_one(
            {"_id": uuid4(), **sold, "reference": reference, "state": "waiting", "at": now}
        )
        coin = {"chain": "tron", "token": "usdt", "is_test": True, "state": "ended"}
        await db["credit_checkouts"].insert_one(
            {"_id": uuid4(), **sold, **coin, "created_at": now, "updated_at": now}
        )

    person.call(go)


def counts(person: Owner) -> dict[str, int]:
    async def go() -> dict[str, int]:
        return {name: await person.db[name].count_documents({}) for name in OF_ACCOUNT}

    found: dict[str, int] = person.call(go)
    return found


def test_everything_is_in_the_download(app: FastAPI, client: TestClient, owner: Owner) -> None:
    other = new_owner(app, client, "other@example.com")
    fill(owner, "TX-MINE")
    fill(other, "TX-OTHER")
    store = owner.add_store("Bee")

    async def work() -> None:
        opened, job = await begin(owner.db, owner.id, store_id=store.id)
        await end(owner.db, opened, job, "succeeded", {"calls": 1})

    owner.call(work)
    file = get(owner)
    account = json.loads(file.read("data.json"))["account"]
    credits = account["credits"]
    assert credits["left"] == 300 - NAMES - 12
    assert len(credits["changes"]) == NAMES + 2  # all of them, and not only one page
    newest = credits["changes"][0]
    assert (newest["what"], newest["amount"], newest["store"]) == ("held", -12, "Bee")
    assert [one["amount"] for one in credits["months"]] == [300]
    assert account["credit_payments"][0]["reference"] == "TX-MINE"
    assert account["credit_checkouts"][0]["credits"] == 500
    whole = file.read("data.json").decode() + file.read("index.html").decode()
    assert "TX-OTHER" not in whole and str(other.id) not in whole
    assert "Credits" in file.read("index.html").decode()


def test_an_account_without_credits(owner: Owner) -> None:
    account = json.loads(get(owner).read("data.json"))["account"]
    assert account["credits"] == {"left": 0, "purses": [], "months": [], "changes": []}
    assert account["credit_payments"] == [] and account["credit_checkouts"] == []


def test_nothing_is_left_of_a_deleted_account(
    app: FastAPI, client: TestClient, owner: Owner
) -> None:
    other = new_owner(app, client, "other@example.com")
    fill(owner, "TX-MINE")
    fill(other, "TX-OTHER")
    alone = {name: count // 2 for name, count in counts(owner).items()}
    assert owner.post(f"{API}/account/deletion", {"password": PASSWORD}).status_code == 200
    pass_time(owner)
    assert counts(other) == alone and all(alone.values())

    async def mine() -> list[Any]:
        query = {"$or": [{"account_id": owner.id}, {"_id": owner.id}]}
        return [await owner.db[name].find_one(query) for name in OF_ACCOUNT]

    assert owner.call(mine) == [None] * len(OF_ACCOUNT)
    assert owner.call(CreditData(owner.db).wrong_sums) == []


def test_the_timer_brings_nothing_back(app: FastAPI, client: TestClient, owner: Owner) -> None:
    """A month that was paid, and begins only after the account is gone."""
    from store_builder.core.database import SignData
    from store_builder.credits.keeping import look

    watcher = new_owner(app, client, "other@example.com")
    fill(owner, "TX-MINE")
    owner.post(f"{API}/account/deletion", {"password": PASSWORD})
    pass_time(owner)
    later = datetime.now(UTC) + timedelta(days=90)
    watcher.call(look, CreditData(watcher.db), SignData(watcher.db), later)
    assert sum(counts(watcher).values()) == 0
