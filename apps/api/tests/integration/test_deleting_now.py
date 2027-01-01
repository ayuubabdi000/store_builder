"""Deleting a store at once, with a link in an email (013, story 3, FR-1211 to FR-1219)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.accounts.purge import clean_after_restore
from store_builder.auth.service import hash_token
from store_builder.core.database import STORE_COLLECTIONS, AccessData, LeavingData, SilentData
from store_builder.operator.command import Refused, gone
from tests.filled import OF_PEOPLE, PASSWORD, Owner, Store, counts, everything, new_owner
from tests.letters import Mailbox
from tests.shop import API

BOSS = "boss@example.com"
NOW = datetime.now(UTC)
OPEN = {  # what a real order has
    "state": "new",
    "is_test": False,
    "step": "to_deliver",
    "steps": [{"step": "to_deliver", "at": NOW, "by": "shopper", "note": ""}],
    "delivery": {"kind": "collect", "name": "Shop", "price_minor": 0, "time": ""},
    "payment": {"kind": "cash"},
    "goods_minor": 200,
    "customer_phone": "+252610000000",
}


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    app.state.settings.mail_provider = "pretend"
    person = new_owner(app, client, "amina@example.com")
    confirmed(person)
    return person


@pytest.fixture
def post(app: FastAPI, client: TestClient, owner: Owner, tmp_path: Path) -> Mailbox:
    box = Mailbox(app, client, tmp_path)
    box.deliver()  # what came with signing up
    return box


def confirmed(person: Owner, **more: Any) -> None:
    async def change() -> None:
        fields = {"confirmed_at": datetime.now(UTC), **more}
        await person.db["users"].update_one({"_id": person.id}, {"$set": fields})

    person.call(change)


def ready(person: Owner, name: str) -> Store:
    """Without an open order, which every example store has none of."""
    store = person.add_store(name)

    async def end() -> None:
        done = {"$set": {"state": "done"}}
        await person.db["orders"].update_many({"store_id": store.id}, done)

    person.call(end)
    return store


def ask(person: Owner, store: Store, **changes: Any) -> Any:
    body = {"name": store.name, "password": PASSWORD, **changes}
    return person.post(f"{store.path}/deletion/now", body)


def press(person: Owner, store: Store, key: str) -> Any:
    return person.post(f"{store.path}/deletion/now/confirm", {"key": key})


def link(person: Owner, store: Store, post: Mailbox) -> str:
    assert (answer := ask(person, store)).status_code == 202, answer.text
    return post.key(person.email)


def code(answer: Any) -> str:
    return str(answer.json()["error"]["code"])


def reasons(person: Owner, store: Store) -> list[str]:
    seen = person.client.get(f"{store.path}/deletion/now")
    assert seen.status_code == 200, seen.text
    return [one["why"] for one in seen.json()["closed"]]


def work(person: Owner, later: float = 6) -> None:
    """The worker looks, a moment later."""
    person.call(LeavingData(person.db).delete_due, datetime.now(UTC) + timedelta(seconds=later))


def change(person: Owner, name: str, store: Store, **fields: Any) -> None:
    async def go() -> None:
        query = {"_id" if name == "stores" else "store_id": store.id}
        await person.db[name].update_many(query, {"$set": fields})

    person.call(go)


def test_the_whole_way(owner: Owner, post: Mailbox) -> None:
    before = owner.call(counts, owner.db)
    keep, away = ready(owner, "Keep"), ready(owner, "Gone")
    seen = owner.client.get(f"{away.path}/deletion/now").json()
    assert (seen["closed"], seen["name"], seen["code_needed"]) == ([], "Gone", False)
    assert (seen["products"], seen["orders"], seen["receipts"]) == (1, 1, 1)
    key = link(owner, away, post)
    letter = post.letters(owner.email)[-1]
    assert "“Gone”" in letter["text"] and "This was not you?" in letter["text"]
    looked = owner.post(f"{API}/auth/links/look", {"key": key}).json()
    assert looked["kind"] == "delete_store" and looked["workspace_id"] == str(away.workspace)
    work(owner)
    assert "closed_for" not in owner.record(away)  # asking and looking change nothing

    assert press(owner, away, key).status_code == 202
    assert owner.record(away)["closed_for"] == ["deletion"]  # at once
    sent = len(post.letters(owner.email))
    work(owner)
    assert owner.record(away) is None and owner.record(keep) is not None
    left = owner.call(counts, owner.db)
    for name in STORE_COLLECTIONS:
        assert left[name] == before[name] + 1, name
    text = owner.call(everything, owner.db)
    assert "Gone" not in text and away.address not in text and "Keep" in text

    async def soon() -> None:
        past = {"$set": {"next_at": datetime.now(UTC)}}
        await owner.db["messages"].update_many({"state": "waiting"}, past)

    owner.call(soon)
    letters = post.letters(owner.email)
    assert len(letters) == sent + 1 and "is gone" in letters[-1]["text"]
    assert owner.client.get(away.path).status_code == 404


def test_the_other_store_is_the_same_letter_by_letter(owner: Owner, post: Mailbox) -> None:
    keep, away = ready(owner, "Keep"), ready(owner, "Gone")

    async def all_of_it() -> str:
        found = [repr(await owner.db["stores"].find_one({"_id": keep.id}))]
        for name in sorted(STORE_COLLECTIONS):
            found += [repr(o) for o in await owner.db[name].find({"store_id": keep.id}).to_list()]
        found.append(repr(await owner.db["users"].find_one({"_id": owner.id})))
        return "\n".join(found)

    before = owner.call(all_of_it)
    press(owner, away, link(owner, away, post))
    work(owner)
    assert owner.record(away) is None and owner.call(all_of_it) == before


def test_each_proof_is_needed(owner: Owner, post: Mailbox) -> None:
    """SC-1207: the name, the password, the link, and the last button. The code: see below."""
    store = ready(owner, "Honey")
    assert code(ask(owner, store, name="Money")) == "wrong_name"
    assert code(ask(owner, store, password="not my password")) == "wrong_password"
    assert not [one for one in post.letters(owner.email) if one["kind"] == "delete_store"]
    assert code(press(owner, store, "x" * 43)) == "link_over"
    key = link(owner, store, post)
    owner.post(f"{API}/auth/links/look", {"key": key})
    assert code(owner.post(f"{API}/auth/links", {"key": key})) == "sign_in_first"
    work(owner)
    assert "closed_for" not in owner.record(store)


def test_with_a_second_step(app: FastAPI, owner: Owner, post: Mailbox) -> None:
    app.state.settings.account_secret = SecretStr("s" * 32)
    store = ready(owner, "Honey")
    step = {"number": b"n" * 16, "on_since": NOW, "spare": [], "last_step": 0}
    confirmed(owner, second_step=step)
    assert owner.client.get(f"{store.path}/deletion/now").json()["code_needed"] is True
    assert code(ask(owner, store)) == code(ask(owner, store, code="000000")) == "wrong_code"


def test_a_link_works_once_and_only_the_newest(owner: Owner, post: Mailbox) -> None:
    store, other = ready(owner, "Honey"), ready(owner, "Wax")
    first = link(owner, store, post)
    of_other = link(owner, other, post)  # ends nothing of the first store
    assert code(press(owner, store, of_other)) == "not_your_link"
    second = link(owner, store, post)
    assert code(press(owner, store, first)) == "link_over"

    async def an_hour_later() -> None:
        past = datetime.now(UTC) - timedelta(seconds=1)
        await owner.db["links"].update_many({"on_store": store.id}, {"$set": {"expires_at": past}})

    owner.call(an_hour_later)
    assert code(press(owner, store, second)) == "link_over"
    third = link(owner, store, post)
    assert press(owner, store, third).status_code == 202
    assert code(press(owner, store, third)) == "link_over"
    assert press(owner, other, of_other).status_code == 202


def test_the_link_is_used_up_in_the_same_change(owner: Owner, post: Mailbox) -> None:
    """Two presses at the same moment both pass the first look. Only one of them deletes."""
    store = ready(owner, "Honey")
    number, now = hash_token(link(owner, store, post)), datetime.now(UTC)
    leaving = LeavingData(owner.db)
    assert owner.call(leaving.delete_now, uuid4(), number, owner.id, now) is False
    assert owner.call(leaving.delete_now, store.id, number, uuid4(), now) is False
    assert "closed_for" not in owner.record(store)
    assert owner.call(leaving.delete_now, store.id, number, owner.id, now) is True
    assert owner.call(leaving.delete_now, store.id, number, owner.id, now) is False


def test_when_it_is_closed(app: FastAPI, owner: Owner, post: Mailbox) -> None:
    """Each reason of FR-1214. The 14 days are always possible."""
    store = ready(owner, "Honey")
    key = link(owner, store, post)
    now = datetime.now(UTC)

    def closed(why: str) -> None:
        assert reasons(owner, store) == [why]
        assert code(ask(owner, store)) == "delete_now_closed"
        assert code(press(owner, store, key)) == "delete_now_closed"  # checked again at the end
        assert "deletion" not in owner.record(store).get("closed_for", [])

    app.state.settings.mail_provider = "off"
    closed("no_mail")
    app.state.settings.mail_provider = "pretend"
    change(owner, "orders", store, **OPEN)
    closed("open_orders")
    assert owner.client.get(f"{store.path}/deletion/now").json()["closed"][0]["orders"] == [1]
    change(owner, "orders", store, state="done")
    change(owner, "stores", store, closed_for=["operator"])
    closed("blocked")
    change(owner, "stores", store, closed_for=[])

    async def report(state: str) -> None:
        await owner.db["reports"].delete_many({})
        about = {"on_store": store.id, "reason": "other", "text": "x", "state": state}
        await owner.db["reports"].insert_one({"_id": uuid4(), **about, "created_at": now})

    owner.call(report, "new")
    closed("reported")
    owner.call(report, "kept")
    confirmed(owner, email_changed_at=now - timedelta(days=6.9))
    closed("address_new")
    confirmed(owner, email_changed_at=now - timedelta(days=7.1))

    async def silent(there: bool) -> None:
        await owner.db["silent_addresses"].delete_many({})
        if there:
            about = {"reason": "no_mailbox", "since": now, "over_at": now + timedelta(days=9)}
            number = SilentData.print_of("AMINA@example.com ")
            await owner.db["silent_addresses"].insert_one({"_id": number, **about})

    owner.call(silent, True)
    closed("address_silent")
    owner.call(silent, False)

    async def unsure() -> None:
        await owner.db["users"].update_one({"_id": owner.id}, {"$unset": {"confirmed_at": 1}})

    owner.call(unsure)
    closed("not_confirmed")
    body = {"name": store.name, "password": PASSWORD}
    assert owner.post(f"{store.path}/deletion", body).status_code == 200


def test_a_new_address_is_remembered(owner: Owner, post: Mailbox) -> None:
    store = ready(owner, "Honey")
    body = {"email": "new@example.com", "password": PASSWORD}
    assert owner.post(f"{API}/account/email", body).status_code < 300
    key = post.key("new@example.com")
    assert owner.post(f"{API}/auth/links", {"key": key}).status_code == 200
    assert reasons(owner, store) == ["address_new"]


def test_an_order_at_the_same_moment(
    owner: Owner, post: Mailbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = ready(owner, "Honey")
    key = link(owner, store, post)
    real = LeavingData.delete_now

    async def and_an_order(self: LeavingData, *given: Any) -> bool:
        await owner.db["orders"].update_many({"store_id": store.id}, {"$set": OPEN})
        return await real(self, *given)

    monkeypatch.setattr(LeavingData, "delete_now", and_an_order)
    assert code(press(owner, store, key)) == "delete_now_closed"
    work(owner)
    assert owner.record(store)["closed_for"] == ["owner"]  # offline, and complete
    assert not [one for one in post.letters(owner.email) if one["kind"] == "store_gone"]


def test_a_store_that_waits_already(owner: Owner, post: Mailbox) -> None:
    store = ready(owner, "Honey")
    owner.post(f"{store.path}/deletion", {"name": store.name, "password": PASSWORD})
    assert press(owner, store, link(owner, store, post)).status_code == 202
    work(owner)
    assert owner.record(store) is None

    async def entries() -> int:
        return await owner.db["deletions"].count_documents({"subject_id": store.id})

    assert owner.call(entries) == 1


def test_a_stop_in_the_middle(owner: Owner, post: Mailbox, monkeypatch: pytest.MonkeyPatch) -> None:
    store = ready(owner, "Honey")
    press(owner, store, link(owner, store, post))
    real = LeavingData._remove

    async def broken(self: LeavingData, name: str, query: Any) -> None:
        if name == "products":
            raise ConnectionError("stopped")
        await real(self, name, query)

    monkeypatch.setattr(LeavingData, "_remove", broken)
    work(owner)
    assert owner.record(store)["closed_for"] == ["deletion"]
    monkeypatch.setattr(LeavingData, "_remove", real)
    work(owner)
    assert owner.record(store) is None and "Honey" not in owner.call(everything, owner.db)


def test_after_a_restore(app: FastAPI, client: TestClient, owner: Owner, post: Mailbox) -> None:
    """On the same server the list is kept. On a new one, the operator has the number (SC-1206)."""
    boss = new_owner(app, client, BOSS)
    app.state.settings.operator_account = BOSS
    store = ready(owner, "Honey")

    async def copy() -> dict[str, list[dict[str, Any]]]:
        names = STORE_COLLECTIONS | OF_PEOPLE
        return {name: await owner.db[name].find().to_list() for name in names}

    backup = owner.call(copy)
    press(owner, store, link(owner, store, post))
    work(owner)

    async def soon() -> None:
        past = {"$set": {"next_at": datetime.now(UTC)}}
        await owner.db["messages"].update_many({"state": "waiting"}, past)

    owner.call(soon)
    [letter] = [one for one in post.letters(boss.email) if one["kind"] == "gone_for_operator"]
    assert "Honey" not in repr(letter) and "amina" not in repr(letter)
    [command] = [line for line in letter["text"].splitlines() if "command gone" in line]
    number = command.rpartition(" ")[2]
    assert number == str(store.id)

    async def restore(*, new_server: bool) -> None:
        for name, records in backup.items():
            await owner.db[name].delete_many({})
            if records:
                await owner.db[name].insert_many(records)
        if new_server:
            await owner.db["deletions"].delete_many({})
        await owner.db["server"].insert_one({"_id": "restored", "count": 1})
        assert await clean_after_restore(owner.db)

    owner.call(lambda: restore(new_server=False))
    assert owner.record(store) is None
    owner.call(lambda: restore(new_server=True))
    assert owner.record(store) is not None  # here somebody has to help
    leaving = LeavingData(owner.db)
    assert "was here again" in owner.call(gone, leaving, number)
    assert owner.record(store) is None and "Honey" not in owner.call(everything, owner.db)
    assert "Nothing was needed" in owner.call(gone, leaving, number)
    with pytest.raises(Refused):
        owner.call(gone, leaving, "honey")


def test_what_the_operator_can_see(owner: Owner, post: Mailbox) -> None:
    store = ready(owner, "Honey")
    press(owner, store, link(owner, store, post))

    async def read() -> list[dict[str, Any]]:
        return await owner.db["operator_log"].find({"action": "store_deleted_now"}).to_list()

    [entry] = owner.call(read)
    assert entry["on_store"] == store.id and "Honey" not in repr(entry)


async def test_the_name_of_a_store(app_db: Any) -> None:
    assert await AccessData(app_db).store_name(uuid4()) is None
