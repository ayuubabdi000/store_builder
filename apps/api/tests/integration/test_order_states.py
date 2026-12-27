"""Working through orders: states, two windows, pages, and the search (FR-201 to FR-207)."""

import io
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.logging import JsonFormatter
from tests.filled import Owner, Store, new_owner
from tests.security.test_store_isolation import EXAMPLES

NOW = datetime.now(UTC)
OLD = object()  # an order from before there were states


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


def order(owner: Owner, store: Store, number: int, state: Any = "new", **more: Any) -> None:
    fields = {} if state is OLD else {"state": state, "revision": 1}
    record = {
        **EXAMPLES["orders"], "_id": uuid4(), "store_id": store.id, "cart_id": uuid4(),
        "number": number, **fields, **more,
    }  # fmt: skip

    async def add() -> None:
        await owner.db["orders"].insert_one(record)

    owner.call(add)


def get(owner: Owner, store: Store, path: str = "", **query: Any) -> Any:
    answer = owner.client.get(f"{store.path}/orders{path}", params=query)
    assert answer.status_code == 200, answer.text
    return answer.json()


def change(owner: Owner, store: Store, number: int, state: str, revision: int = 1) -> Any:
    body = {"state": state, "revision": revision}
    return owner.post(f"{store.path}/orders/{number}/state", body)


def find(owner: Owner, store: Store, text: str, page: int = 1) -> list[int]:
    answer = owner.post(f"{store.path}/orders/search", {"text": text, "page": page})
    assert answer.status_code == 200, answer.text
    return [one["number"] for one in answer.json()["orders"]]


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def test_done_and_back(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1)
    assert get(owner, honey, "/1")["state_changed_at"] is None
    done = change(owner, honey, 1, "done").json()
    assert (done["state"], done["revision"]) == ("done", 2) and done["state_changed_at"]
    assert get(owner, honey)["counts"] == {"new": 0, "done": 1, "canceled": 0}
    back = change(owner, honey, 1, "new", 2).json()
    assert (back["state"], back["revision"]) == ("new", 3)


def test_canceled_for_good(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1)
    assert change(owner, honey, 1, "canceled").json()["state"] == "canceled"
    for state in ("new", "done", "canceled"):
        refused = change(owner, honey, 1, state, 2)
        assert refused.status_code == 409 and code(refused) == "order_canceled"
    order(owner, honey, 2, "done")
    assert code(change(owner, honey, 2, "canceled")) == "cannot_cancel"
    assert get(owner, honey, "/2")["state"] == "done"


def test_two_windows(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1)
    assert change(owner, honey, 1, "done").status_code == 200
    late = change(owner, honey, 1, "canceled")  # it still shows the order as new
    assert late.status_code == 409 and code(late) == "order_changed"
    assert get(owner, honey, "/1")["state"] == "done"


def test_an_order_from_before_there_were_states(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, OLD)
    seen = get(owner, honey, "/1")
    assert (seen["state"], seen["revision"]) == ("new", 1)
    assert get(owner, honey)["counts"]["new"] == 1
    assert [one["number"] for one in get(owner, honey, state="new")["orders"]] == [1]
    assert change(owner, honey, 1, "done").json()["revision"] == 2


def test_nothing_else_can_be_changed(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1)
    before = get(owner, honey, "/1")
    body = {"state": "done", "revision": 1, "total_minor": 1}
    assert owner.post(f"{honey.path}/orders/1/state", body).status_code == 422
    assert change(owner, honey, 1, "paid").status_code == 422
    assert change(owner, honey, 1, "done", 0).status_code == 422
    assert get(owner, honey, "/1") == before
    after = change(owner, honey, 1, "done").json()
    same = ("items", "total_minor", "currency", "customer_name", "created_at")
    assert all(after[name] == before[name] for name in same)


def test_every_order_is_on_one_page(owner: Owner, honey: Store) -> None:
    for number in range(1, 61):
        order(owner, honey, number, "done" if number % 3 == 0 else "new")
    pages = [get(owner, honey, page=page) for page in (1, 2, 3, 4)]
    assert [len(one["orders"]) for one in pages] == [25, 25, 10, 0]
    numbers = [one["number"] for page in pages for one in page["orders"]]
    assert numbers == list(range(60, 0, -1))
    done = get(owner, honey, state="done")
    assert done["total"] == 20 and {one["state"] for one in done["orders"]} == {"done"}
    assert done["counts"] == {"new": 40, "done": 20, "canceled": 0}
    for wrong in ({"page": 0}, {"state": "paid"}):
        assert owner.client.get(f"{honey.path}/orders", params=wrong).status_code == 422


def test_finding_an_order(owner: Owner, honey: Store) -> None:
    order(owner, honey, 7, customer_name="Asha Noor", customer_email="asha@example.com")
    order(owner, honey, 17, customer_name="Yusuf (home)", customer_email="yusuf@example.com")
    gone = {"customer_name": None, "customer_email": None, "details_until": None}
    order(owner, honey, 18, **gone)
    over = NOW - timedelta(minutes=1)  # the worker has not deleted these details yet
    order(owner, honey, 19, customer_name="Asha Late", details_until=over)
    assert find(owner, honey, "7") == [7] and find(owner, honey, " #17 ") == [17]
    assert find(owner, honey, "ASHA") == [7]
    assert find(owner, honey, "yusuf@") == [17]
    assert find(owner, honey, "example.com") == [17, 7]
    # A text is never a pattern.
    assert find(owner, honey, ".*") == [] and find(owner, honey, "(home)") == [17]
    assert find(owner, honey, "999999999999") == []
    path = f"{honey.path}/orders/search"
    for text in ("", "a", "x" * 101):
        assert owner.post(path, {"text": text}).status_code == 422
    assert owner.post(path, {"text": {"$ne": ""}}).status_code == 422


def test_nobody_else_reaches_them(app: FastAPI, client: TestClient, owner: Owner,
                                  honey: Store) -> None:  # fmt: skip
    order(owner, honey, 1)
    stranger = new_owner(app, client, "stranger@example.com")
    wax = stranger.add_store("Wax")
    for who, status in ((stranger.client, 404), (client, 401)):
        assert who.get(f"{honey.path}/orders/1").status_code == status
        body = {"state": "done", "revision": 1}
        assert who.post(f"{honey.path}/orders/1/state", json=body).status_code == status
        asked = who.post(f"{honey.path}/orders/search", json={"text": "asha"})
        assert asked.status_code == status
    assert stranger.client.get(f"{wax.path}/orders/99").status_code == 404
    assert get(owner, honey, "/1")["state"] == "new"


def test_a_blocked_account_only_looks(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1)

    async def block() -> None:
        blocked = {"reason": "Only a test.", "at": NOW}
        await owner.db["users"].update_one({"_id": owner.id}, {"$set": {"blocked": blocked}})

    owner.call(block)
    refused = change(owner, honey, 1, "done")
    assert refused.status_code == 403 and code(refused) == "blocked"
    assert get(owner, honey, "/1")["state"] == "new"


def test_no_name_in_logs_or_history(owner: Owner, honey: Store) -> None:
    order(owner, honey, 1, customer_name="Planted Person", customer_email="planted@example.com")
    written = io.StringIO()
    handler = logging.StreamHandler(written)
    handler.setFormatter(JsonFormatter())
    logging.getLogger().addHandler(handler)
    try:
        assert find(owner, honey, "Planted Person") == [1]
        assert change(owner, honey, 1, "done").status_code == 200
    finally:
        logging.getLogger().removeHandler(handler)

    async def history() -> list[Any]:
        return await owner.db["events"].find({"type": "order.changed"}).to_list()

    [event] = owner.call(history)
    assert event["details"] == {"number": 1, "before": "new", "after": "done"}
    assert "orders" in written.getvalue()
    for text in (written.getvalue(), repr(event)):
        assert "lanted" not in text
