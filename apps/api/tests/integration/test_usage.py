"""Fair use: limits for each owner (FR-328 to FR-330)."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import OWN_FAILURES, RetentionData, StoreData, UsageData
from store_builder.jobs.queue import FAILURES, ClaimedJob, JobQueueData, cancel, claim_next, enqueue
from store_builder.usage.limits import NORMAL, Allowance, Needs, month_of
from tests.fakes.coding_model import FakeModel
from tests.filled import Owner, new_owner
from tests.integration.test_deployments import created, deploy, publish
from tests.shop import API, CONTACT, Shop


@pytest.fixture(autouse=True)
def limits(app: FastAPI) -> Iterator[None]:
    app.state.settings.owner_limits = "on"
    yield
    app.state.settings.owner_limits = "off"


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


def give(owner: Owner, **own: int) -> None:
    async def go() -> None:
        await owner.db["users"].update_one({"_id": owner.id}, {"$set": {"limits": own}})

    owner.call(go)


def used(owner: Owner) -> dict[str, int]:
    seen = owner.client.get(f"{API}/account").json()["use"]
    return {name: one["used"] for name, one in seen.items()}


def code(answer: Any) -> str:
    return answer.json()["error"]["code"]


def test_what_an_owner_sees(owner: Owner) -> None:
    owner.add_store("Honey", online=False)
    use = owner.client.get(f"{API}/account").json()["use"]
    assert set(use) == {"stores", "online", "ai", "searches", "pictures"}
    assert {name: one["limit"] for name, one in use.items()} == NORMAL
    assert use["stores"]["used"] == 1 and use["stores"]["resets_at"] is None
    now, resets = datetime.now(UTC), datetime.fromisoformat(use["ai"]["resets_at"])
    assert resets > now and resets.day == 1 and resets.hour == 0


def test_only_so_many_stores(owner: Owner) -> None:
    give(owner, stores=3)
    with ThreadPoolExecutor(6) as people:
        made = list(
            people.map(lambda n: owner.post(f"{API}/workspaces", {"name": f"Store {n}"}), range(6))
        )
    assert sorted(one.status_code for one in made) == [201] * 3 + [409] * 3
    refused = next(one for one in made if one.status_code == 409)
    assert code(refused) == "limit_reached" and "3" in refused.json()["error"]["message"]


async def queue_in_new_store(owner: Owner, needs: Needs, limits: dict[str, int]) -> dict:
    from uuid import uuid4

    store = StoreData(owner.db, uuid4())
    store.allowance = Allowance(owner.id, {**NORMAL, **limits})
    return {"store": store, "job": await enqueue(store, "x", 1, owner.id, needs=needs)}


def test_twenty_at_once_stay_within(owner: Owner) -> None:
    import asyncio

    async def go() -> list[Any]:
        tries = (queue_in_new_store(owner, Needs(ai=1, pictures=3), {"ai": 7}) for _ in range(20))
        return await asyncio.gather(*tries, return_exceptions=True)

    answers = owner.call(go)
    assert sum(isinstance(one, dict) for one in answers) == 7
    assert {one.body.code for one in answers if not isinstance(one, dict)} == {"limit_reached"}
    assert used(owner)["ai"] == 7 and used(owner)["pictures"] == 21


def finish(
    owner: Owner, how: str, usage: dict, needs: Needs, code: str = "unexpected"
) -> dict[str, int]:
    """Runs one job to its end, and returns what then counts."""

    async def go() -> None:
        made = await queue_in_new_store(owner, needs, {})
        if how == "cancelled":
            await owner.db["jobs"].update_one({}, {"$set": {"usage": usage}})
            await cancel(made["store"], made["job"]["_id"], owner.id)
            return
        from datetime import timedelta

        job = await claim_next(JobQueueData(owner.db), timedelta(seconds=30))
        assert isinstance(job, ClaimedJob)
        await owner.db["jobs"].update_one({}, {"$set": {"usage": usage}})
        await (job.succeed() if how == "succeeded" else job.fail(code))

    owner.call(go)
    return used(owner)


@pytest.mark.parametrize(
    ("how", "usage", "counts"),
    [
        ("succeeded", {"calls": 3, "searches": 4}, {"ai": 1, "searches": 4, "pictures": 0}),
        ("succeeded", {"images": 2}, {"ai": 0, "searches": 0, "pictures": 2}),
        ("failed", {"calls": 9, "searches": 9, "images": 1}, {"ai": 0, "searches": 0}),
        ("cancelled", {"calls": 1, "searches": 2}, {"ai": 1, "searches": 2, "pictures": 0}),
        ("cancelled", {}, {"ai": 0, "searches": 0, "pictures": 0}),
    ],
)
def test_what_counts(owner: Owner, how: str, usage: dict, counts: dict) -> None:
    seen = finish(owner, how, usage, Needs(ai=1, searches=30, pictures=5))
    assert {name: seen[name] for name in counts} == counts


def test_failures_have_an_end(owner: Owner, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ten of them are free in a month. A failure of a service never counts (FR-330)."""
    monkeypatch.setattr(UsageData, "FREE_FAILURES", 2)
    worked = {"calls": 9, "searches": 4}

    def fail(code: str, usage: dict = worked) -> tuple[int, int]:
        async def clear() -> None:
            await owner.db["jobs"].delete_many({})

        seen = finish(owner, "failed", usage, Needs(ai=1, searches=30), code)
        owner.call(clear)
        return seen["ai"], seen["searches"]

    assert [fail("change_failed") for _ in range(2)] == [(0, 0), (0, 0)]
    # Neither these, nor a request that never reached the AI, use up the free ones.
    for code in ("model_unavailable", "unexpected", "sandbox_unavailable", "content_changed"):
        assert fail(code) == (0, 0), code
    assert fail("model_refused", {}) == (0, 0)
    assert fail("change_failed") == (1, 4)
    assert fail("model_unavailable") == (1, 4)
    assert fail("usage_limit") == (2, 8)


def test_every_code_is_known() -> None:
    assert set(FAILURES) >= OWN_FAILURES


def test_it_is_given_back_once(owner: Owner) -> None:
    finish(owner, "succeeded", {"calls": 1, "searches": 4}, Needs(ai=1, searches=30))

    async def again() -> None:
        [job] = await owner.db["jobs"].find().to_list()
        assert job["settled"] is True
        await StoreData(owner.db, job["store_id"]).settle(job["_id"])
        # A program that stopped just before giving back: the hourly look finds it.
        await owner.db["jobs"].update_one({}, {"$set": {"settled": False}})
        await owner.db["usage"].update_one({}, {"$inc": {"searches": 26}})
        await RetentionData(owner.db).settle_finished()
        await RetentionData(owner.db).settle_finished()

    before = used(owner)
    owner.call(again)
    assert used(owner) == before


def test_a_search_uses_what_is_left(owner: Owner) -> None:
    async def go(limit: int) -> Any:
        try:
            made = await queue_in_new_store(owner, Needs(searches=30, least=5), {"searches": limit})
        except Exception as refused:
            return refused
        return made["job"]["reserved"]["searches"]

    assert owner.call(go, 42) == 30
    assert owner.call(go, 42) == 12
    assert owner.call(go, 42).body.code == "limit_reached"


def test_a_new_month_is_a_new_beginning(owner: Owner) -> None:
    async def go() -> None:
        old = month_of(datetime(2020, 1, 5, tzinfo=UTC))
        await queue_in_new_store(owner, Needs(ai=1), {"ai": 1})
        await owner.db["usage"].update_one({}, {"$set": {"month": old}})
        await queue_in_new_store(owner, Needs(ai=1), {"ai": 1})

    owner.call(go)
    assert used(owner)["ai"] == 1


def test_through_the_pages(app: FastAPI, shop: Shop) -> None:
    """A real job, with a limit that is reached during the work."""

    async def limit(**own: int) -> None:
        await shop.db["users"].update_one({}, {"$set": {"limits": own}})

    account = f"{API}/account"

    async def set_ai(number: int) -> None:
        await limit(ai=number)

    shop.call(set_ai, 1)
    shop.start()
    assert shop.client.get(account).json()["use"]["ai"]["used"] == 1
    shop.call(set_ai, 0)  # what has begun is finished
    from tests.fakes.coding_model import plan

    assert shop.work(FakeModel(plan()))["status"] == "waiting_for_approval"
    job = shop.job()["id"]
    assert shop.client.post(f"{shop.path}/jobs/{job}/cancel").status_code == 200
    refused = shop.client.post(f"{shop.path}/jobs", json={"kind": "create_store"})
    assert refused.status_code == 409 and code(refused) == "limit_reached"
    error = refused.json()["error"]
    assert "AI" in error["message"] and error["work_saved"] is True
    # By hand, everything still works, and one can always leave.
    assert shop.client.get(f"{shop.path}/brief").status_code == 200
    assert shop.client.put(f"{shop.path}/contact", json=CONTACT).status_code == 200


def test_one_store_online(shop: Shop, app: FastAPI) -> None:
    app.state.settings.deployment_provider = "fake"
    assert publish(shop, created(shop))["status"] == "succeeded"

    async def second() -> None:
        [user] = await shop.db["users"].find().to_list()
        from uuid import uuid4

        from tests.filled import Store, fill

        global OTHER
        OTHER = Store(uuid4(), uuid4(), "Second", f"second-{uuid4().hex[:6]}")
        await fill(shop.db, user["_id"], OTHER, True)
        await shop.db["stores"].update_one(
            {"_id": OTHER.id}, {"$set": {"closed_for": ["owner"], "contact": {**CONTACT}}}
        )

    shop.call(second)
    refused = shop.client.post(f"{OTHER.path}/online")
    assert refused.status_code == 409 and code(refused) == "limit_reached"
    assert shop.post("offline").status_code == 200
    assert shop.client.post(f"{OTHER.path}/online").status_code == 200
    back = shop.post("online")
    assert back.status_code == 409 and code(back) == "limit_reached"
    [version] = shop.records("store_versions", {"store_id": {"$ne": OTHER.id}})
    again = deploy(shop, str(version["_id"]))
    assert again.status_code == 409


OTHER: Any = None


def test_the_operator_has_no_limits(app: FastAPI, owner: Owner) -> None:
    give(owner, stores=0)
    app.state.settings.operator_account = "Amina@example.com"
    assert owner.post(f"{API}/workspaces", {"name": "Mine"}).status_code == 201
    assert owner.client.get(f"{API}/account").json()["use"] == {}


def test_a_note_before_it_runs_out(owner: Owner) -> None:
    async def go(count: int) -> None:
        for _ in range(count):
            await queue_in_new_store(owner, Needs(ai=1), {"ai": 10})

    give(owner, ai=10)
    owner.call(go, 7)
    assert owner.client.get(f"{API}/notes").json()["near"] == []
    owner.call(go, 1)
    [near] = owner.client.get(f"{API}/notes").json()["near"]
    assert (near["what"], near["used"], near["limit"]) == ("ai", 8, 10)
