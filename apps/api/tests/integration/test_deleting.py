"""Deleting a store or an account, with time to think (FR-309 to FR-311, FR-313)."""

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.accounts.deleting import delete_what_is_due
from store_builder.accounts.purge import clean_after_restore
from store_builder.core.database import (
    STORE_COLLECTIONS,
    Database,
    DuplicateRecord,
    HostedData,
    LeavingData,
)
from tests.filled import OF_NOBODY, OF_PEOPLE, PASSWORD, Owner, counts, everything, new_owner
from tests.shop import API

ACCOUNT = f"{API}/account/deletion"


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


@pytest.fixture
def other(app: FastAPI, client: TestClient) -> Owner:
    person = new_owner(app, client, "yusuf@example.com")
    person.add_store("Dates")
    person.add_store("Draft", online=False)
    return person


def ask(owner: Owner, store: Any, **changes: Any) -> Any:
    body = {"name": store.name, "password": PASSWORD, **changes}
    return owner.post(f"{store.path}/deletion", body)


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def pass_time(owner: Owner) -> None:
    """Makes every waiting deletion due, and lets the worker look once."""

    async def go() -> None:
        now = datetime.now(UTC)
        await owner.db["deletions"].update_many({"state": "waiting"}, {"$set": {"due_at": now}})
        await LeavingData(owner.db).delete_due(now)

    owner.call(go)


async def test_every_collection_is_known(admin_db: Database) -> None:
    """A new collection must be on one of the lists, or it could be forgotten when deleting."""
    names = {n for n in await admin_db.list_collection_names() if not n.startswith("system.")}
    assert names == STORE_COLLECTIONS | OF_PEOPLE | OF_NOBODY


async def leave_a_link(owner: Owner) -> None:
    now = datetime.now(UTC)
    link = {"token_hash": b"x", "kind": "password", "user_id": owner.id, "email": owner.email}
    await owner.db["links"].insert_one(
        {"_id": uuid4(), **link, "created_at": now, "expires_at": now + timedelta(hours=1)}
    )
    message = {"kind": "password", "email": owner.email, "state": "waiting", "tries": 0}
    await owner.db["messages"].insert_one(
        {"_id": uuid4(), **message, "created_at": now, "next_at": now}
    )


def test_a_deleted_store_leaves_nothing(owner: Owner, other: Owner) -> None:
    before = owner.call(counts, owner.db)
    keep, gone = owner.add_store("Keep"), owner.add_store("Gone")
    with_both = owner.call(counts, owner.db)
    asked = ask(owner, gone)
    assert asked.status_code == 200, asked.text
    due = datetime.fromisoformat(asked.json()["delete_at"])
    assert timedelta(days=13.9) < due - datetime.now(UTC) <= timedelta(days=14)
    assert owner.record(gone)["closed_for"] == ["deletion"]

    owner.call(LeavingData(owner.db).delete_due, datetime.now(UTC))
    with_both["events"] += 1  # the request itself
    assert owner.call(counts, owner.db) == with_both  # nothing goes before its time
    pass_time(owner)
    assert owner.record(gone) is None and owner.record(keep) is not None
    left = owner.call(counts, owner.db)
    for name in STORE_COLLECTIONS | OF_PEOPLE - {
        "users",
        "sessions",
        "links",
        "messages",
        "reports",
        "usage",
    }:
        assert left[name] == before[name] + 1, name
    text = owner.call(everything, owner.db)
    assert "Gone" not in text and gone.address not in text and "Keep" in text
    assert owner.client.get(gone.path).status_code == 404


def test_a_deleted_account_leaves_nothing(owner: Owner, other: Owner) -> None:
    before = owner.call(counts, owner.db)
    stores = [owner.add_store("Honey"), owner.add_store("Wax", online=False)]
    refused = owner.post(ACCOUNT, {"password": "a wrong password here"})
    assert refused.status_code == 403 and code(refused) == "wrong_password"
    assert owner.post(ACCOUNT, {"password": PASSWORD}).status_code == 200
    assert all(owner.record(one)["closed_for"] == ["deletion"] for one in stores)
    owner.call(leave_a_link, owner)
    # No new store, but the person can still look at what they have.
    assert code(owner.post(f"{API}/workspaces", {"name": "New"})) == "being_deleted"
    assert owner.client.get(f"{API}/account").json()["delete_at"]
    pass_time(owner)
    left = owner.call(counts, owner.db)
    before.subtract({"users": 1, "sessions": 1})
    assert left == before
    text = owner.call(everything, owner.db)
    for word in ("amina", "Honey", "Wax", str(owner.id.hex)):
        assert word not in text
    assert owner.client.get(f"{API}/auth/me").status_code == 401
    assert other.client.get(other.stores[0].path).status_code == 200
    again = owner.post(f"{API}/auth/register", {"email": owner.email, "password": PASSWORD})
    assert again.status_code == 201  # a new start, with nothing of the old one
    assert owner.client.get(f"{API}/workspaces").json() == []


def test_name_and_password_are_needed(owner: Owner) -> None:
    store = owner.add_store("Honey")
    assert code(ask(owner, store, name="Money")) == "wrong_name"
    assert code(ask(owner, store, password="not my password")) == "wrong_password"
    assert "closed_for" not in owner.record(store)
    # Nobody can guess for long. Counting begins again each quarter of an hour, also during a test.
    tries = (ask(owner, store, password="not my password").status_code for _ in range(25))
    assert 429 in tries
    assert ask(owner, store).status_code == 429


def test_the_name_may_be_typed_loosely(owner: Owner) -> None:
    assert ask(owner, owner.add_store("Honey"), name="  honey ").status_code == 200


def test_changing_ones_mind(owner: Owner) -> None:
    store, draft = owner.add_store("Honey"), owner.add_store("Wax", online=False)
    for one in (store, draft):
        ask(owner, one)
        assert code(ask(owner, one)) == "being_deleted"
        assert owner.client.delete(f"{one.path}/deletion").status_code == 200
        assert owner.client.delete(f"{one.path}/deletion").status_code == 200
    assert owner.record(store)["closed_for"] == ["owner"]  # it stays offline
    assert owner.record(draft)["closed_for"] == []  # it never was online
    pass_time(owner)
    assert owner.record(store) and owner.record(draft)
    assert ask(owner, store).status_code == 200  # and once more


def test_changing_ones_mind_about_the_account(owner: Owner) -> None:
    store, alone = owner.add_store("Honey"), owner.add_store("Alone")
    ask(owner, alone)
    owner.post(ACCOUNT, {"password": PASSWORD})
    assert owner.client.delete(ACCOUNT).status_code == 200
    assert owner.record(store)["closed_for"] == ["owner"]
    assert owner.record(alone)["closed_for"] == ["deletion"]  # it had a request of its own
    pass_time(owner)
    assert owner.record(store) and not owner.record(alone)
    assert owner.client.get(f"{API}/account").json()["delete_at"] is None


def test_changing_ones_mind_at_the_last_moment(
    owner: Owner, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Either the store stays complete, or it is gone. Never something in between."""
    early, late = owner.add_store("Early"), owner.add_store("Late")
    complete = owner.call(counts, owner.db)
    for store in (early, late):
        ask(owner, store)
    real = LeavingData._delete

    async def after_a_click(self: LeavingData, entry: dict) -> bool:
        if entry["subject_id"] == early.id:  # the worker has read the list already
            assert await self.withdraw(early.id) is True
        return await real(self, entry)

    remove = LeavingData._remove
    answers = []

    async def while_deleting(self: LeavingData, name: str, query: Any) -> None:
        answers.append(await self.withdraw(late.id))
        await remove(self, name, query)

    monkeypatch.setattr(LeavingData, "_delete", after_a_click)
    monkeypatch.setattr(LeavingData, "_remove", while_deleting)
    pass_time(owner)
    assert owner.record(early)["closed_for"] == ["owner"] and owner.record(late) is None
    assert answers and not any(answers)
    left = owner.call(counts, owner.db)
    assert left["products"] == complete["products"] - 1


def test_nothing_else_can_change_meanwhile(owner: Owner) -> None:
    store = owner.add_store("Honey")
    ask(owner, store)
    for path in ("offline", "online", "jobs", "brief/submit"):
        refused = owner.post(f"{store.path}/{path}", {"kind": "create_store"})
        assert refused.status_code == 409 and code(refused) == "being_deleted", path
    assert owner.client.put(f"{store.path}/brief", json={}).status_code == 409
    for path in ("", "/brief", "/products", "/orders", "/deployments"):
        assert owner.client.get(store.path + path).status_code == 200, path


def test_running_work_is_stopped(owner: Owner) -> None:
    store = owner.add_store("Honey")

    async def job(steps: list[dict]) -> None:
        change = {"status": "running", "steps": steps}
        await owner.db["jobs"].update_one({"store_id": store.id}, {"$set": change})

    owner.call(job, [{"name": "go_live", "status": "running"}])
    assert code(ask(owner, store)) == "too_late"  # for a moment
    owner.call(job, [])
    assert ask(owner, store).status_code == 200

    async def read() -> Any:
        return await owner.db["jobs"].find_one({"store_id": store.id})

    assert owner.call(read)["status"] == "cancelled"


@pytest.mark.parametrize("stop_at", ["orders", "jobs", "workspaces", "stores", "users"])
def test_a_stop_in_the_middle(
    owner: Owner, other: Owner, stop_at: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next look finishes what an interrupted one began."""
    owner.add_store("Honey")
    before = owner.call(counts, owner.db)
    owner.post(ACCOUNT, {"password": PASSWORD})
    real = LeavingData._remove

    async def broken(self: LeavingData, name: str, query: Any) -> None:
        if name == stop_at:
            raise ConnectionError("stopped")
        await real(self, name, query)

    monkeypatch.setattr(LeavingData, "_remove", broken)
    pass_time(owner)
    assert owner.call(counts, owner.db)[stop_at] == before[stop_at]
    monkeypatch.setattr(LeavingData, "_remove", real)
    pass_time(owner)
    text = owner.call(everything, owner.db)
    assert "amina" not in text and "Honey" not in text
    assert other.client.get(other.stores[0].path).status_code == 200


def test_the_worker_does_it_by_itself(owner: Owner) -> None:
    store = owner.add_store("Honey")
    ask(owner, store)

    async def go() -> None:
        await owner.db["deletions"].update_many({}, {"$set": {"due_at": datetime.now(UTC)}})
        working = asyncio.create_task(delete_what_is_due(LeavingData(owner.db), pause=0.01))
        async with asyncio.timeout(20):
            while await owner.db["stores"].find_one({"_id": store.id}):  # noqa: ASYNC110
                await asyncio.sleep(0.02)
        working.cancel()
        await asyncio.wait({working})

    owner.call(go)


def test_the_address_is_never_given_away(owner: Owner, other: Owner) -> None:
    store = owner.add_store("Honey")
    ask(owner, store)
    pass_time(owner)

    async def read() -> list[dict]:
        return await owner.db["deletions"].find().to_list()

    [entry] = owner.call(read)
    assert entry["state"] == "finished"
    assert entry["address_hash"] == hashlib.sha256(store.address.encode()).digest()

    async def take(name: str) -> bool:
        shown = await other.db["stores"].find_one({"_id": other.stores[0].id})
        return await HostedData(other.db).show(shown["shown_deployment_id"], name)

    with pytest.raises(DuplicateRecord):
        other.call(take, store.address)
    assert other.call(take, "another-name") is True


def test_a_restored_backup_brings_nothing_back(owner: Owner, other: Owner) -> None:
    """The backup is older than all requests. Only the entries of `deletions` were kept."""
    gone, waiting, kept = (owner.add_store(name) for name in ("Gone", "Waiting", "Kept"))

    async def copy() -> dict[str, list[dict]]:
        names = STORE_COLLECTIONS | OF_PEOPLE
        return {name: await owner.db[name].find().to_list() for name in names}

    backup = owner.call(copy)
    ask(owner, gone)
    pass_time(owner)
    ask(owner, waiting)
    ask(owner, kept)
    owner.client.delete(f"{kept.path}/deletion")
    forgotten = owner.post(f"{kept.path}/orders/1/forget")
    assert forgotten.status_code == 204, forgotten.text

    async def restore() -> None:
        for name, records in backup.items():
            await owner.db[name].delete_many({})
            if records:
                await owner.db[name].insert_many(records)
        assert await clean_after_restore(owner.db) is False  # nothing to do without the mark
        assert await owner.db["stores"].find_one({"_id": gone.id})
        await owner.db["server"].insert_one({"_id": "restored", "count": 1})
        assert await clean_after_restore(owner.db) is True
        assert await clean_after_restore(owner.db) is False  # only once

    owner.call(restore)
    assert owner.record(gone) is None
    assert owner.record(waiting)["closed_for"] == ["deletion"]
    assert owner.record(kept).get("closed_for", []) == []
    assert "Gone" not in owner.call(everything, owner.db)
    # Everybody signs in again.
    assert owner.client.get(f"{API}/auth/me").status_code == 401
    assert owner.post(
        f"{API}/auth/sign-in", {"email": owner.email, "password": PASSWORD}
    ).is_success
    [order] = owner.client.get(f"{kept.path}/orders").json()["orders"]
    assert order["customer_name"] is None


def test_a_backup_from_the_time_for_thinking(owner: Owner) -> None:
    """The backup says "being deleted", but the owner had changed their mind."""
    store = owner.add_store("Honey")
    ask(owner, store)

    async def go() -> None:
        old = await owner.db["stores"].find_one({"_id": store.id})
        await owner.db["deletions"].update_many({}, {"$set": {"state": "withdrawn"}})
        await owner.db["stores"].replace_one({"_id": store.id}, old)
        await owner.db["server"].insert_one({"_id": "restored", "count": 1})
        await clean_after_restore(owner.db)

    owner.call(go)
    assert owner.record(store)["closed_for"] == ["owner"]


async def test_one_request_for_each(app_db: Database) -> None:
    entry = {
        "kind": "store",
        "subject_id": UUID(int=1),
        "requested_at": datetime.now(UTC),
        "due_at": datetime.now(UTC),
        "state": "waiting",
    }
    await app_db["deletions"].insert_one({"_id": uuid4(), **entry})
    with pytest.raises(Exception, match="duplicate"):
        await app_db["deletions"].insert_one({"_id": uuid4(), **entry})
