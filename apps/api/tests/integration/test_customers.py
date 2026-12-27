"""Who ordered, for how much, and forgetting them completely (FR-218, FR-219, NFR-202)."""

import io
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import LeavingData, RetentionData
from store_builder.core.logging import JsonFormatter
from tests.filled import Owner, Store, new_owner
from tests.security.test_store_isolation import EXAMPLES

NOW = datetime.now(UTC)
ASHA, YUSUF = "asha@example.com", "yusuf@example.com"


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


@pytest.fixture
def honey(owner: Owner) -> Store:
    store = owner.add_store("Honey")

    async def empty() -> None:
        await owner.db["orders"].delete_many({"store_id": store.id})

    owner.call(empty)
    return store


def order(owner: Owner, store: Store, number: int, name: str | None, email: str | None,
          total: int = 1000, state: str | None = "new", until: Any = NOW + timedelta(days=5),
          ) -> dict[str, Any]:  # fmt: skip
    record = {
        **EXAMPLES["orders"], "_id": uuid4(), "store_id": store.id, "cart_id": uuid4(),
        "number": number, "customer_name": name, "customer_email": email,
        "details_until": until if email else None, "total_minor": total,
        "created_at": NOW - timedelta(days=30 - number),
        **({"state": state, "revision": 1} if state else {}),
    }  # fmt: skip

    async def add() -> None:
        await owner.db["orders"].insert_one(record)

    owner.call(add)
    return record


def people(owner: Owner, store: Store, page: int = 1) -> Any:
    answer = owner.client.get(f"{store.path}/customers", params={"page": page})
    assert answer.status_code == 200, answer.text
    return answer.json()


def saved(owner: Owner, collection: str, query: Any) -> list[dict[str, Any]]:
    async def read() -> list[dict[str, Any]]:
        return await owner.db[collection].find(query).sort("number", 1).to_list()

    return owner.call(read)


def test_one_email_address_is_one_customer(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, "Asha", ASHA, 1000, state=None)  # from before there were states
    order(owner, honey, 2, "Yusuf Ali", YUSUF, 700)
    order(owner, honey, 3, "Asha Noor", ASHA, 500, state="done")
    order(owner, honey, 4, "Asha N.", ASHA, 9000, state="canceled")
    found = people(owner, honey)
    assert found["total"] == 2 and found["without_details"] == 0
    first, second = found["customers"]
    # The newest order names the person. A canceled one is listed, but not part of the sum.
    assert (first["name"], first["email"], first["order"]) == ("Asha N.", ASHA, 4)
    assert (first["orders"], first["total_minor"], first["currency"]) == (3, 1500, "USD")
    assert (second["name"], second["orders"], second["total_minor"]) == ("Yusuf Ali", 1, 700)
    # Any of their orders leads to the same person.
    for number in (1, 3, 4):
        one = owner.client.get(f"{honey.path}/customers/{number}").json()
        assert one["customer"] == first
        assert [each["number"] for each in one["orders"]] == [4, 3, 1]


def test_who_is_not_known_any_more(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, None, None)
    order(owner, honey, 2, "Asha", ASHA, until=NOW - timedelta(minutes=1))  # not deleted yet
    order(owner, honey, 3, "Asha", ASHA, 500)
    found = people(owner, honey)
    assert found["without_details"] == 2 and found["total"] == 1
    assert (found["customers"][0]["orders"], found["customers"][0]["total_minor"]) == (1, 500)
    for number in (1, 2, 99):
        assert owner.client.get(f"{honey.path}/customers/{number}").status_code == 404
        assert owner.post(f"{honey.path}/customers/{number}/forget").status_code == 404
    # The deletion after 30 days stays as it is (NFR-203).
    assert owner.call(RetentionData(owner.db).forget_shoppers, NOW + timedelta(days=31)) >= 2
    assert people(owner, honey) == {"total": 0, "customers": [], "without_details": 3}


def test_everybody_is_on_one_page(owner: Owner, honey: Store) -> None:
    for number in range(1, 31):
        order(owner, honey, number, f"Person {number}", f"person{number}@example.com")
    pages = [people(owner, honey, page) for page in (1, 2, 3)]
    assert [len(one["customers"]) for one in pages] == [25, 5, 0]
    names = [one["order"] for page in pages for one in page["customers"]]
    assert names == list(range(30, 0, -1)) and pages[1]["total"] == 30
    assert owner.client.get(f"{honey.path}/customers?page=0").status_code == 422


def test_forgetting_somebody_completely(owner: Owner, honey: Store) -> None:
    first = order(owner, honey, 1, "Asha", ASHA, 1000)
    order(owner, honey, 2, "Asha Noor", ASHA, 500, until=NOW - timedelta(minutes=1))
    order(owner, honey, 3, "Asha Noor", ASHA, 700, state="done")
    order(owner, honey, 4, "Yusuf", YUSUF, 300)
    wax = owner.add_store("Wax")  # its order has the same address
    before = owner.client.get(f"{honey.path}/overview?zone=UTC&days=30").json()
    answer = owner.post(f"{honey.path}/customers/3/forget")
    assert answer.status_code == 200 and answer.json() == {"orders": 3}
    # Gone from every order, also from one that was only hidden. The orders and sums stay.
    for one in saved(owner, "orders", {"store_id": honey.id, "number": {"$lt": 4}}):
        assert one["customer_name"] is one["customer_email"] is one["details_until"] is None
        assert one["total_minor"] in (1000, 500, 700)
    assert [one["name"] for one in people(owner, honey)["customers"]] == ["Yusuf"]
    after = owner.client.get(f"{honey.path}/overview?zone=UTC&days=30").json()
    assert after["sales"] == before["sales"] and after["orders"] == before["orders"]
    assert saved(owner, "orders", {"store_id": wax.id})[0]["customer_email"] == ASHA
    assert owner.post(f"{honey.path}/customers/3/forget").status_code == 404  # nobody is there now
    [event] = saved(owner, "events", {"type": "customer.forgotten"})
    assert event["details"] == {"orders": 3}

    # A backup from before brings the name back, and it is deleted again.
    async def restore() -> None:
        same = {"customer_name": "Asha", "customer_email": ASHA, "details_until": NOW}
        await owner.db["orders"].update_one({"_id": first["_id"]}, {"$set": same})

    owner.call(restore)
    owner.call(LeavingData(owner.db).clean_restored)
    [again] = saved(owner, "orders", {"_id": first["_id"]})
    assert again["customer_name"] is again["customer_email"] is None


def test_no_name_in_addresses_logs_or_history(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, "Planted Person", "planted@example.com")
    written = io.StringIO()
    handler = logging.StreamHandler(written)
    handler.setFormatter(JsonFormatter())
    logging.getLogger().addHandler(handler)
    try:
        assert people(owner, honey)["customers"][0]["name"] == "Planted Person"
        assert owner.client.get(f"{honey.path}/customers/1").status_code == 200
        assert owner.post(f"{honey.path}/customers/1/forget").status_code == 200
    finally:
        logging.getLogger().removeHandler(handler)
    assert "customers" in written.getvalue()
    kept = [saved(owner, name, {}) for name in ("events", "deletions", "orders")]
    for text in (written.getvalue(), repr(kept)):
        assert "lanted" not in text


def test_nobody_else(app: FastAPI, client: TestClient, owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, "Asha", ASHA)
    stranger = new_owner(app, client, "stranger@example.com")
    for who, status in ((stranger.client, 404), (client, 401)):
        assert who.get(f"{honey.path}/customers").status_code == status
        assert who.get(f"{honey.path}/customers/1").status_code == status
        assert who.post(f"{honey.path}/customers/1/forget").status_code == status
    wax = stranger.add_store("Wax")
    theirs = people(stranger, wax)
    assert [one["email"] for one in theirs["customers"]] == [ASHA]  # only from their own order
    assert theirs["customers"][0]["orders"] == 1
    assert people(owner, honey)["total"] == 1
