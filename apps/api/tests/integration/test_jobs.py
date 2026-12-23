"""The queue and worker (FR-011, FR-012, NFR-006, NFR-007)."""

import asyncio
import os
import subprocess
import sys
from collections import Counter
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from store_builder.core.database import Database, DatabaseUnavailable, JobQueueData, StoreData
from store_builder.core.errors import AppError
from store_builder.core.events import job_history, new_event, record_event
from store_builder.jobs.kinds import JobKind, Waiting
from store_builder.jobs.queue import (
    ClaimedJob,
    ClaimLost,
    JobFailed,
    claim_next,
    enqueue,
    resume,
)
from store_builder.jobs.worker import Worker
from tests.conftest import APP_URI, NAME

LEASE = timedelta(seconds=30)
OWNER = uuid4()
Run = Callable[[ClaimedJob], Awaitable[Waiting | None]]


async def ready(_: StoreData) -> None: ...


def worker(db: Database, run: Run, lease: float = 30, **options: float) -> Worker:
    kinds = {"sample": JobKind(run=run, check=ready)}
    return Worker(
        JobQueueData(db), kinds, lease=timedelta(seconds=lease), poll_seconds=0.02, **options
    )


@pytest.fixture
def store(app_db: Database) -> StoreData:
    return StoreData(app_db, uuid4())


async def add(store: StoreData) -> dict:
    return await enqueue(store, "sample", 1, OWNER)


async def saved(store: StoreData) -> dict:
    job = await store.find_one("jobs", {})
    assert job
    return job


async def history(store: StoreData) -> list[str]:
    return [e["type"] for e in await job_history(store, (await saved(store))["_id"])]


async def until(condition: Callable[[], Awaitable[bool]]) -> None:
    async with asyncio.timeout(5):
        while not await condition():  # noqa: ASYNC110
            await asyncio.sleep(0.02)


async def running(store: StoreData) -> bool:
    return (await saved(store))["status"] == "running"


async def abandon(store: StoreData) -> None:
    """As if the worker's computer had lost power a while ago."""
    past = datetime.now(UTC) - timedelta(seconds=1)
    await store.update_one("jobs", {}, {"$set": {"claimed_until": past}})


async def test_a_job_runs_and_its_whole_history_is_kept(app_db: Database, store: StoreData) -> None:
    async def run(job: ClaimedJob) -> None:
        async with job.step("write"):
            pass

    await add(store)
    assert await worker(app_db, run).run_next()
    job = await saved(store)
    assert (job["status"], job["error_code"], job["claim_id"]) == ("succeeded", None, None)
    assert [(s["name"], s["status"], s["runs"]) for s in job["steps"]] == [("write", "done", 1)]
    assert await history(store) == [
        "job.queued",
        "job.claimed",
        "job.step_started",
        "job.step_finished",
        "job.succeeded",
    ]
    events = await job_history(store, job["_id"])
    assert all(e["user_id"] == OWNER and e["store_id"] == store.store_id for e in events)
    assert not await worker(app_db, run).run_next()


async def test_simultaneous_requests_create_one_job(store: StoreData) -> None:
    results = await asyncio.gather(*(add(store) for _ in range(8)), return_exceptions=True)
    refused = [r for r in results if isinstance(r, AppError)]
    job = await saved(store)
    assert len(refused) == 7
    assert {(e.body.code, e.body.job_id) for e in refused} == {("job_running", str(job["_id"]))}
    assert await history(store) == ["job.queued"]


async def test_each_job_goes_to_one_worker(app_db: Database) -> None:
    for _ in range(12):
        await add(StoreData(app_db, uuid4()))
    queue = JobQueueData(app_db)
    claimed = await asyncio.gather(*(claim_next(queue, LEASE) for _ in range(20)))
    counts = Counter(job.id for job in claimed if job)
    assert len(counts) == 12 and set(counts.values()) == {1}


async def test_the_oldest_job_is_first(app_db: Database) -> None:
    stores = [StoreData(app_db, uuid4()) for _ in range(3)]
    for store in stores:
        await add(store)
        await asyncio.sleep(0.005)
    for store in stores:
        job = await claim_next(JobQueueData(app_db), LEASE)
        assert job and job.store.store_id == store.store_id


async def test_a_worker_that_lost_its_job_cannot_change_it(
    app_db: Database, store: StoreData
) -> None:
    await add(store)
    queue = JobQueueData(app_db)
    old = await claim_next(queue, LEASE)
    assert old and await claim_next(queue, LEASE) is None
    await abandon(store)
    new = await claim_next(queue, LEASE)
    assert new and new.id == old.id
    for change in (old.renew(), old.succeed(), old.fail("unexpected"), old.release()):
        with pytest.raises(ClaimLost):
            await change
    with pytest.raises(ClaimLost):
        async with old.step("late"):
            pass
    assert (await saved(store))["steps"] == []
    await new.succeed()


async def test_a_job_that_keeps_stopping_its_worker_is_given_up(
    app_db: Database, store: StoreData
) -> None:
    await add(store)
    queue = JobQueueData(app_db)
    for _ in range(3):
        assert await claim_next(queue, LEASE)
        await abandon(store)
    assert await claim_next(queue, LEASE) is None
    job = await saved(store)
    assert (job["status"], job["error_code"]) == ("failed", "worker_stopped")
    assert (await history(store))[-1] == "job.failed"
    await add(store)  # the store is free again


async def test_failures_have_a_code_and_never_the_details(
    app_db: Database, store: StoreData
) -> None:
    async def breaks(job: ClaimedJob) -> None:
        async with job.step("write"):
            raise RuntimeError("password=hunter2")

    async def expected(job: ClaimedJob) -> None:
        raise JobFailed("worker_stopped")

    async def cancels_itself(job: ClaimedJob) -> None:
        raise asyncio.CancelledError

    for run, code in (
        (breaks, "unexpected"),
        (expected, "worker_stopped"),
        (cancels_itself, "unexpected"),
    ):
        await add(store)
        await worker(app_db, run).run_next()
        found = await store.find("jobs", {}, sort=[("created_at", -1)])
        assert (found[0]["status"], found[0]["error_code"]) == ("failed", code)
    assert "hunter2" not in str(await store.find("jobs", {}) + await store.find("events", {}))
    with pytest.raises(ValueError):
        JobFailed("no message")


async def test_a_job_from_another_version_is_not_run(app_db: Database, store: StoreData) -> None:
    async def run(job: ClaimedJob) -> None:
        raise AssertionError("must not run")

    await enqueue(store, "sample", 99, OWNER)
    await worker(app_db, run).run_next()
    assert (await saved(store))["error_code"] == "workflow_changed"


async def test_waiting_frees_the_worker_and_continues_with_the_answer(
    app_db: Database, store: StoreData
) -> None:
    answers = []

    async def run(job: ClaimedJob) -> Waiting | None:
        if job.answer is None:
            return Waiting("approve_brand")
        answers.append(job.answer)
        return None

    job_id = (await add(store))["_id"]
    one = worker(app_db, run)
    await one.run_next()
    job = await saved(store)
    assert (job["status"], job["waiting_for"]) == ("waiting_for_approval", "approve_brand")
    assert not await one.run_next()
    with pytest.raises(AppError):
        await add(store)
    with pytest.raises(AppError):
        await resume(StoreData(app_db, uuid4()), job_id, OWNER, "approve_brand", {"ok": True})

    await resume(store, job_id, OWNER, "approve_brand", {"ok": True})
    with pytest.raises(AppError):  # a double click
        await resume(store, job_id, OWNER, "approve_brand", {"ok": False})
    await one.run_next()
    assert [a["ok"] for a in answers] == [True]
    assert (await saved(store))["status"] == "succeeded"


async def test_long_work_keeps_its_claim(app_db: Database, store: StoreData) -> None:
    async def run(job: ClaimedJob) -> None:
        await asyncio.sleep(1.5)

    await add(store)
    task = asyncio.create_task(worker(app_db, run, lease=0.6).run_next())
    queue = JobQueueData(app_db)
    await until(lambda: running(store))
    while not task.done():
        other = await claim_next(queue, LEASE)
        assert other is None or task.done(), "the job was taken while it was running"
        await asyncio.sleep(0.1)
    job = await saved(store)
    assert (job["status"], job["attempts"]) == ("succeeded", 1)


async def test_work_stops_when_the_claim_is_lost(app_db: Database, store: StoreData) -> None:
    stopped = asyncio.Event()

    async def run(job: ClaimedJob) -> None:
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            stopped.set()
            raise

    await add(store)
    task = asyncio.create_task(worker(app_db, run, lease=0.6).run_next())

    await until(lambda: running(store))
    await store.update_one("jobs", {}, {"$set": {"claim_id": uuid4()}})
    async with asyncio.timeout(5):
        await task
    assert stopped.is_set()
    assert (await saved(store))["status"] == "running"  # it belongs to the other worker


async def test_stopping_the_worker_gives_the_job_back_at_once(
    app_db: Database, store: StoreData
) -> None:
    async def slow(job: ClaimedJob) -> None:
        async with job.step("slow"):
            await asyncio.sleep(30)

    async def quick(job: ClaimedJob) -> None:
        async with job.step("slow"):
            pass

    async def started() -> bool:
        return bool((await saved(store))["steps"])

    await add(store)
    stop = asyncio.Event()
    task = asyncio.create_task(worker(app_db, slow, stop_seconds=0.1).run(stop))
    await until(started)
    stop.set()
    async with asyncio.timeout(5):
        await task
    job = await saved(store)
    assert (job["status"], job["claim_id"]) == ("queued", None)
    assert await worker(app_db, quick).run_next()
    job = await saved(store)
    assert (job["status"], job["steps"][0]["runs"]) == ("succeeded", 2)


async def test_a_lost_database_connection_leaves_the_job_for_later(
    app_db: Database, store: StoreData
) -> None:
    async def run(job: ClaimedJob) -> None:
        raise DatabaseUnavailable("gone")

    await add(store)
    assert await worker(app_db, run).run_next()
    assert (await saved(store))["status"] == "running"


async def test_steps_can_run_side_by_side(app_db: Database, store: StoreData) -> None:
    async def run(job: ClaimedJob) -> None:
        async def one(name: str) -> None:
            async with job.step(name):
                await asyncio.sleep(0.01)

        await asyncio.gather(*(one(f"s{i}") for i in range(6)))

    await add(store)
    await worker(app_db, run).run_next()
    steps = (await saved(store))["steps"]
    assert {(s["name"], s["status"]) for s in steps} == {(f"s{i}", "done") for i in range(6)}


async def test_a_change_and_its_event_are_saved_together(
    app_db: Database, store: StoreData
) -> None:
    await add(store)
    broken = {**new_event("job.failed"), "created_at": "not a date"}
    with pytest.raises(Exception, match="failed validation"):
        await store.update_one("jobs", {}, {"$set": {"status": "failed"}}, event=broken)
    assert (await saved(store))["status"] == "queued"


async def test_events_hide_secrets(store: StoreData) -> None:
    await record_event(store, new_event("tool.denied", api_key="abc123", note="Bearer abc123"))
    assert "abc123" not in str(await store.find("events", {}))


async def test_a_real_worker_killed_partway_is_replaced(store: StoreData) -> None:
    now = datetime.now(UTC)
    await store.insert("briefs", {"_id": uuid4(), "updated_at": now})
    await add(store)

    def start(mode: str) -> int:
        return subprocess.run(  # noqa: S603
            [sys.executable, "-m", "tests.worker_process", NAME, mode],
            cwd=Path(__file__).parents[2],
            env={**os.environ, "WORKER_TEST_URI": APP_URI},
            timeout=30,
        ).returncode

    assert await asyncio.to_thread(start, "crash") == 42
    job = await saved(store)
    assert (job["status"], [s["status"] for s in job["steps"]]) == ("running", ["done", "running"])

    assert await asyncio.to_thread(start, "finish") == 0
    job = await saved(store)
    assert (job["status"], job["attempts"]) == ("succeeded", 2)
    assert [(s["name"], s["status"]) for s in job["steps"]] == [
        ("first", "done"),
        ("second", "done"),
    ]
    assert (await history(store)).count("job.claimed") == 2
