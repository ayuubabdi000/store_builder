"""Publishes one approved version of a store (FR-032 to FR-035).

The version is built where shoppers cannot see it, tested there, and only then gets the store's
public address. Until that last step nothing changes for shoppers. Every step can be repeated.
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from store_builder.commerce.products import slug_of
from store_builder.commerce.storefront_routes import approved_products
from store_builder.commerce.versions import VersionError, rebuild
from store_builder.core.database import (
    Change,
    DatabaseUnavailable,
    Insert,
    NoRoom,
    Record,
    Room,
    StoreChange,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.deployments.base import (
    Built,
    Publisher,
    PublishRefused,
    PublishUnavailable,
    Release,
)
from store_builder.deployments.smoke import STAMP, SmokeFailed, smoke_test, stamp
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import POINT_OF_NO_RETURN, ClaimedJob, ClaimLost, JobFailed, enqueue
from store_builder.sandbox.provider import MOST_SHOPS

logger = logging.getLogger(__name__)
DEPLOYMENTS = "deployments"
KIND = "publish_store"
LONGEST_BUILD = 10 * 60.0  # seconds
TEST_TIME = timedelta(minutes=5)  # how long a closed store may be read by its own first test
CREATE_ATTEMPTS = 3
Status = Literal["building", "status_unknown", "verifying"]


async def passed_checks(store: StoreData, version: Record) -> list[str]:
    """The checks that this version passed, or nothing if any of them failed (FR-032)."""
    found = await store.find(
        "events",
        {"job_id": version["job_id"], "type": "store.checked"},
        sort=[("created_at", -1)],
        limit=1,
    )
    checks = found[0]["details"]["checks"] if found else []
    if not all(check["passed"] for check in checks):
        return []
    return [check["name"] for check in checks]


def not_checked() -> AppError:
    return AppError(
        409,
        "not_checked",
        "This version did not pass its checks, so it cannot be published.",
        "Choose another version.",
        work_saved=True,
    )


async def approve_and_queue(
    store: StoreData, version_id: UUID, user_id: UUID, provider: str, api_url: str
) -> Record:
    """Records who approved which version, together with the work that this starts (FR-033)."""
    version = await store.find_one("store_versions", {"_id": version_id})
    if version is None:
        raise not_found()
    if not await passed_checks(store, version):
        raise not_checked()
    live = await store.find_one(DEPLOYMENTS, {"status": "live"})
    if live and live["version_id"] == version_id:
        raise AppError(
            409, "already_live", "This version is already online.", "Open your store.",
            work_saved=True,
        )  # fmt: skip
    now = datetime.now(UTC)
    subject = {"subject_type": "store_version", "subject_id": version_id}
    approval = await store.find_one("approvals", {**subject, "decision": "approved"})
    parts: list[Insert] = []
    if approval is None:
        approval = {
            "_id": uuid4(), "user_id": user_id, **subject, "decision": "approved",
            "created_at": now,
        }  # fmt: skip
        parts.append(Insert("approvals", [approval]))
    job_id = uuid4()
    deployment: Record = {
        "_id": uuid5(NAMESPACE_URL, f"{job_id}/deployment"),
        "job_id": job_id,
        "version_id": version_id,
        "approval_id": approval["_id"],
        "status": "queued",
        "provider": provider,
        "provider_id": None,
        "url": None,
        "error_code": None,
        "created_at": now,
        "finished_at": None,
    }
    # Every click is recorded, also when the version was approved before.
    event = new_event("approval.recorded", user_id=user_id, job_id=job_id, **subject)
    parts += [Insert(DEPLOYMENTS, [deployment]), Insert("events", [event])]
    details = {"deployment_id": deployment["_id"], "api_url": api_url}
    return await enqueue(
        store, KIND, PUBLISH_STORE.version, user_id, details=details, job_id=job_id, together=parts
    )


@dataclass(frozen=True)
class Plan:
    """Everything that is needed to publish, worked out before anything is sent."""

    release: Release
    stamp: bytes
    brand: str
    name: str  # the first part of the public address


async def _run(job: ClaimedJob) -> None:
    deployment = await job.store.find_one(DEPLOYMENTS, {"_id": job.input["deployment_id"]})
    if deployment is None:
        raise JobFailed("version_unusable")
    if deployment["status"] == "live":
        return  # already saved, just before a restart
    publisher = job.services.publisher
    if publisher is None or publisher.name != deployment["provider"]:
        await _give_up(job, deployment, "publish_unavailable")
        raise JobFailed("publish_unavailable")
    try:
        await _publish(job, publisher, deployment)
    except JobFailed as failure:
        await _put_back(job, publisher)
        await _give_up(job, deployment, failure.code)
        raise
    except PublishRefused as refused:
        logger.warning("not published", extra={**job.log_fields, "reason": str(refused)})
        await _put_back(job, publisher)
        await _give_up(job, deployment, refused.code)
        raise JobFailed(refused.code) from refused
    except (ClaimLost, DatabaseUnavailable):
        raise  # nothing can be saved now, and another worker may go on
    except Exception:
        await _put_back(job, publisher)
        await _give_up(job, deployment, "unexpected")
        raise


async def _publish(job: ClaimedJob, publisher: Publisher, deployment: Record) -> None:
    async with job.step("prepare_publish"):
        await _keep_room(job, deployment)
        plan = await _prepare(job, deployment)
    async with job.step("upload_store"):
        built = await _build(job, publisher, deployment, plan.release)
    async with job.step("test_store"):
        await _mark(job, deployment, "verifying", built)
        await _test(job, publisher, built.address, plan)
    async with job.step(POINT_OF_NO_RETURN):
        await _go_live(job, publisher, deployment, built, plan)


def _room(deployment: Record, state: Literal["kept", "used", "gone"]) -> list[Room]:
    """Only our own servers have places. Another hosting service looks after itself."""
    return [Room(state, MOST_SHOPS)] if deployment["provider"] == "server" else []


async def _keep_room(job: ClaimedJob, deployment: Record) -> None:
    """Again before each long part, because the job may have waited for longer than a place does."""
    try:
        await job.save_together(*_room(deployment, "kept"))
    except NoRoom:
        raise JobFailed("server_full") from None


async def _prepare(job: ClaimedJob, deployment: Record) -> Plan:
    """Rebuilds the approved version, and confirms that it is still exactly the same."""
    store, version_id = job.store, deployment["version_id"]
    approval = await store.find_one("approvals", {"_id": deployment["approval_id"]})
    version = await store.find_one("store_versions", {"_id": version_id})
    if (
        approval is None
        or version is None
        or (approval["subject_type"], approval["subject_id"]) != ("store_version", version_id)
        or not await passed_checks(store, version)
    ):
        raise JobFailed("version_unusable")
    try:
        files = await rebuild(store, version_id)
    except VersionError as problem:
        logger.warning("version unusable", extra={**job.log_fields, "reason": str(problem)})
        raise JobFailed("version_unusable") from problem
    config = await store.find_one("store_configs", {"_id": version["config_id"]})
    assert config  # noqa: S101 (the rebuild has just used it)
    brand = config["settings"]["brand"]["name"]
    public_id = (await store.about())["public_id"]
    mark = stamp(public_id, str(version_id))
    live = await store.find_one(DEPLOYMENTS, {"status": "live"})
    name = f"{slug_of(brand)[:40].strip('-')}-{store.store_id.hex[:8]}"
    if live and live["url"]:  # a store keeps its address
        name = _name_in(live["url"])
    release = Release(
        deployment_id=deployment["_id"],
        project=f"store-{store.store_id.hex}",
        files={**files, f"public/{STAMP}": mark},
        settings={"STORE_API_URL": job.input["api_url"], "STORE_PUBLIC_ID": public_id},
    )
    return Plan(release, mark, brand, name)


async def _mark(
    job: ClaimedJob, deployment: Record, status: Status, built: Built | None = None
) -> None:
    fields: Record = {"status": status}
    if built:
        fields["provider_id"] = built.id
    await job.save_together(Change(DEPLOYMENTS, {"_id": deployment["_id"]}, {"$set": fields}))


async def _build(
    job: ClaimedJob, publisher: Publisher, deployment: Record, release: Release
) -> Built:
    built = await _create(job, publisher, deployment, release)
    await _mark(job, deployment, "building", built)
    started_event = job.event("deployment.started", deployment_id=deployment["_id"])
    await job.save_together(Insert("events", [started_event]))
    unknown = False
    started = time.monotonic()
    while built.state == "building":
        if time.monotonic() - started > LONGEST_BUILD:
            raise JobFailed("publish_slow")
        await asyncio.sleep(job.services.publish_pause)
        try:
            built = await publisher.read(built.id)
        except PublishUnavailable:
            if not unknown:
                await _mark(job, deployment, "status_unknown")
            unknown = True
            continue
        if unknown:
            await _mark(job, deployment, "building")
            unknown = False
    if built.state == "failed":
        logger.warning("build failed", extra={**job.log_fields, "reason": built.reason})
        raise JobFailed("publish_build")
    return built


async def _create(
    job: ClaimedJob, publisher: Publisher, deployment: Record, release: Release
) -> Built:
    """Looks for an earlier one before every try, because an answer may have been lost."""
    for attempt in range(1, CREATE_ATTEMPTS + 1):
        try:
            found = await publisher.find(release.project, release.deployment_id)
            return found or await publisher.create(release)
        except PublishUnavailable as problem:
            logger.warning("no answer", extra={**job.log_fields, "reason": str(problem)})
            await _mark(job, deployment, "status_unknown")
            if attempt < CREATE_ATTEMPTS:
                await asyncio.sleep(job.services.retry_delay(attempt))
    raise JobFailed("publish_unavailable")


async def _test(job: ClaimedJob, publisher: Publisher, address: str, plan: Plan) -> None:
    store = job.store
    products = [(p["slug"], p["name"]) for p in await approved_products(store)]
    if not products:
        raise JobFailed("not_approved")
    # A closed store opens for its own test only. The time limit closes it even after a crash.
    until = datetime.now(UTC) + TEST_TIME
    await job.save_together(StoreChange({"testing_until": until}))
    try:
        async with asyncio.timeout(TEST_TIME.total_seconds() - 10):
            await smoke_test(
                publisher, address, plan.stamp, plan.brand, products, job.services.publish_pause
            )
    except (SmokeFailed, TimeoutError) as problem:
        logger.warning("store failed its test", extra={**job.log_fields, "reason": str(problem)})
        raise JobFailed("publish_test") from problem


async def _go_live(
    job: ClaimedJob, publisher: Publisher, deployment: Record, built: Built, plan: Plan
) -> None:
    await _keep_room(job, deployment)  # before shoppers see anything of the new version
    try:
        url = await publisher.make_live(built.id, plan.name)
    except PublishUnavailable as problem:
        raise JobFailed("publish_unavailable") from problem
    await _test(job, publisher, url, plan)
    now = datetime.now(UTC)
    # A corrected version opens a store that its owner took offline. No other reason goes away.
    offline = (await job.store.about()).get("closed_for") == ["owner"]
    await job.save_together(
        *_room(deployment, "used"),
        Change(DEPLOYMENTS, {"status": "live"}, {"$set": {"status": "replaced"}}),
        Change(
            DEPLOYMENTS,
            {"_id": deployment["_id"]},
            {"$set": {"status": "live", "url": url, "finished_at": now}},
            required=True,
        ),
        StoreChange(
            {
                "status": "live",
                "live_deployment_id": deployment["_id"],
                "public_access": True,
                "testing_until": None,
                **({"closed_for": []} if offline else {}),
            },
            when={"closed_for": ["owner"]} if offline else {},
        ),
        Insert("events", [job.event("deployment.finished", status="live", url=url)]),
    )


async def _put_back(job: ClaimedJob, publisher: Publisher) -> None:
    """The address may have moved already, so it goes back to the version that worked."""
    earlier = await job.store.find_one(DEPLOYMENTS, {"status": "live"})
    record = await job.store.find_one("jobs", {"_id": job.id})
    begun = [step["name"] for step in record["steps"]] if record else []
    if earlier is None or POINT_OF_NO_RETURN not in begun:
        return
    for attempt in range(1, CREATE_ATTEMPTS + 1):
        try:
            await publisher.make_live(earlier["provider_id"], _name_in(earlier["url"]))
            return
        except (PublishUnavailable, PublishRefused):
            logger.exception("could not put the earlier version back", extra=job.log_fields)
            await asyncio.sleep(job.services.retry_delay(attempt))


def _name_in(url: str) -> str:
    return str(urlsplit(url).hostname).split(".")[0]


async def _give_up(job: ClaimedJob, deployment: Record, code: str) -> None:
    fields = {"status": "failed", "error_code": code, "finished_at": datetime.now(UTC)}
    await job.save_together(
        Change(DEPLOYMENTS, {"_id": deployment["_id"]}, {"$set": fields}),
        StoreChange({"testing_until": None}),
        *_room(deployment, "gone"),
        Insert("events", [job.event("deployment.finished", status="failed", code=code)]),
    )


async def _has_its_own_route(_: StoreData) -> None:
    """The deploy route checks the version, because the owner approves exactly that one."""


PUBLISH_STORE = JobKind(_run, _has_its_own_route, startable=False)
