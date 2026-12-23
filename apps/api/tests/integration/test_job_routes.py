from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import JobQueueData, StoreData
from store_builder.core.errors import AppError
from store_builder.jobs.kinds import JobKind, Waiting
from store_builder.jobs.queue import ClaimedJob
from store_builder.jobs.registry import KINDS
from store_builder.jobs.worker import Worker
from tests.conftest import NAME, ORIGIN

API = "/api/v1"


def sign_up(client: TestClient, email: str) -> str:
    body = {"email": email, "password": "a long test password"}
    assert client.post(f"{API}/auth/register", json=body).status_code == 201
    workspace = client.post(f"{API}/workspaces", json={"name": "Shop"}).json()
    return f"{API}/workspaces/{workspace['id']}/jobs"


@pytest.fixture
def jobs(client: TestClient) -> str:
    return sign_up(client, "owner@example.com")


@pytest.fixture
def stranger(app: FastAPI, client: TestClient) -> Iterator[TestClient]:
    other = TestClient(app, headers={"Origin": ORIGIN})
    other.portal = client.portal
    yield other


@pytest.fixture(autouse=True)
def kinds(monkeypatch: pytest.MonkeyPatch) -> None:
    async def ready(_: StoreData) -> None: ...

    async def not_ready(_: StoreData) -> None:
        raise AppError(409, "brief_missing", "Finish your brief first.", "Submit it.")

    async def fails(job: ClaimedJob) -> None:
        async with job.step("write"):
            raise RuntimeError("inner detail")

    async def waits(job: ClaimedJob) -> Waiting:
        return Waiting("approve_brand")

    for name, kind in {
        "fails": JobKind(run=fails, check=ready),
        "waits": JobKind(run=waits, check=ready),
        "early": JobKind(run=waits, check=not_ready),
    }.items():
        monkeypatch.setitem(KINDS, name, kind)


def work(app: FastAPI, client: TestClient) -> None:
    assert client.portal
    client.portal.call(Worker(JobQueueData(app.state.mongo[NAME])).run_next)


def test_status_is_visible_from_start_to_failure(
    app: FastAPI, client: TestClient, jobs: str
) -> None:
    started = client.post(jobs, json={"kind": "fails"})
    assert started.status_code == 202
    assert (started.json()["status"], started.json()["error"]) == ("queued", None)
    address = f"{jobs}/{started.json()['id']}"

    again = client.post(jobs, json={"kind": "fails"})
    assert again.status_code == 409
    assert again.json()["error"]["job_id"] == started.json()["id"]

    work(app, client)
    done = client.get(address).json()
    assert done["status"] == "failed" and done["finished_at"]
    assert done["steps"] == [{"name": "write", "status": "failed"}]
    assert done["error"]["message"] and done["error"]["next_action"]
    assert done["error"]["work_saved"] is True
    assert "inner detail" not in str(done)

    client.post(jobs, json={"kind": "waits"})
    work(app, client)
    listed = client.get(jobs).json()
    assert [(j["kind"], j["status"], j["waiting_for"]) for j in listed] == [
        ("waits", "waiting_for_approval", "approve_brand"),
        ("fails", "failed", None),
    ]


def test_requests_that_cannot_start(client: TestClient, jobs: str) -> None:
    assert client.post(jobs, json={"kind": "early"}).json()["error"]["code"] == "brief_missing"
    assert client.post(jobs, json={"kind": "nope"}).json()["error"]["code"] == "unknown_job"
    for body in ({}, {"kind": 5}, {"kind": "waits", "store_id": str(uuid4())}):
        assert client.post(jobs, json=body).status_code == 422
    assert client.get(jobs).json() == []


def test_jobs_are_private(client: TestClient, jobs: str, stranger: TestClient) -> None:
    job_id = client.post(jobs, json={"kind": "waits"}).json()["id"]
    assert stranger.get(jobs).status_code == 401
    theirs = sign_up(stranger, "stranger@example.com")
    for address in (jobs, f"{jobs}/{job_id}", f"{theirs}/{job_id}", f"{theirs}/not-an-id"):
        assert stranger.get(address).status_code == 404
    assert stranger.post(jobs, json={"kind": "waits"}).status_code == 404
    assert stranger.get(theirs).json() == []
