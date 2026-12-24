"""Creates a store from the shared storefront (FR-020, FR-021, FR-022).

Nothing here is saved twice. A restarted job finds what it saved before, and a store gets its
first version only while it has none.
"""

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter

from store_builder.agents.schemas import Strict
from store_builder.agents.store_builder_agent import arrange_store
from store_builder.commerce.store_config import (
    SCHEMA_VERSION,
    StoreConfig,
    brand_settings,
    config_problems,
)
from store_builder.commerce.storefront_routes import APPROVED, approved_products
from store_builder.commerce.versions import Files, build_source, latest_commit, version_record
from store_builder.core.database import Insert, Record, StoreChange, StoreData
from store_builder.core.errors import AppError
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.sandbox.checks import check_store, passed
from store_builder.sandbox.provider import SandboxUnavailable
from store_builder.workspaces.access import Workspace

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/store", tags=["store"])
Needed = Literal["brand", "products"]
NEXT = {
    ("brand",): "Approve your brand first.",
    ("products",): "Approve your products first.",
    ("brand", "products"): "Approve your brand and your products first.",
}


class StoreView(Strict):
    created: bool
    name: str  # from the approved brand, or empty
    products: int  # how many are approved
    needs: list[Needed]  # what the owner still has to approve


async def _needs(store: StoreData) -> list[Needed]:
    needs: list[Needed] = []
    if await store.find_one("brand_profiles", APPROVED) is None:
        needs.append("brand")
    if await store.find_one("products", APPROVED) is None:
        needs.append("products")
    return needs


@router.get("")
async def read(workspace: Workspace) -> StoreView:
    store = workspace.store
    brand = await store.find_one("brand_profiles", APPROVED)
    return StoreView(
        created=bool((await store.about()).get("current_version_id")),
        name=brand["name"] if brand else "",
        products=len(await approved_products(store)),
        needs=await _needs(store),
    )


async def _check(store: StoreData) -> None:
    if (await store.about()).get("current_version_id"):
        raise AppError(
            409, "store_exists", "Your store is already created.", "Open it.", work_saved=True
        )
    if needs := await _needs(store):
        raise AppError(
            409,
            "not_approved",
            "Your store cannot be created yet.",
            NEXT[tuple(needs)],
            work_saved=True,
        )


async def _run(job: ClaimedJob) -> None:
    if (await job.store.about()).get("current_version_id"):
        return  # already saved, just before a restart
    async with job.step("arrange_store"):
        config = await _arrange(job)
    async with job.step("check_store"):
        commit = await latest_commit()
        files = await build_source(commit, config["settings"])
        await _check_source(job, files)
    async with job.step("save_store"):
        await _save(job, config, commit, files)


async def _arrange(job: ClaimedJob) -> Record:
    """Saved before the checks, so that a restart does not ask the AI again."""
    config_id = uuid5(NAMESPACE_URL, f"{job.id}/config")
    if saved := await job.store.find_one("store_configs", {"_id": config_id}):
        return saved
    settings = await arrange_store(job)
    earlier = await job.store.find("store_configs", {}, sort=[("revision", -1)], limit=1)
    config: Record = {
        "_id": config_id,
        "job_id": job.id,
        "revision": earlier[0]["revision"] + 1 if earlier else 1,
        "schema_version": SCHEMA_VERSION,
        "settings": settings.model_dump(mode="json"),
        "created_at": datetime.now(UTC),
    }
    await job.insert("store_configs", config)
    return config


async def _check_source(job: ClaimedJob, files: Files) -> None:
    if job.services.sandboxes is None:
        raise JobFailed("sandbox_unavailable")
    try:
        results = await check_store(job.services.sandboxes, files)
    except SandboxUnavailable as problem:
        logger.warning("no sandbox", extra={**job.log_fields, "reason": str(problem)})
        raise JobFailed("sandbox_unavailable") from problem
    summary = [
        {"name": r.name, "passed": r.passed, "problems": r.problems, "seconds": r.seconds}
        for r in results
    ]
    await job.save_together(Insert("events", [job.event("store.checked", checks=summary)]))
    if not passed(results):
        logger.warning("store failed its checks", extra={**job.log_fields, "checks": summary})
        raise JobFailed("checks_failed")


async def _save(job: ClaimedJob, config: Record, commit: str, files: Files) -> None:
    products = await approved_products(job.store)
    if not await _still_fits(job.store, config, products):
        raise JobFailed("content_changed")
    version_id = uuid5(NAMESPACE_URL, f"{job.id}/version")
    version = version_record(version_id, 1, commit, config["_id"], "", files, products, job.id)
    await job.save_together(
        StoreChange(
            {"current_version_id": version_id, "status": "provisioned"},
            when={"current_version_id": None},
        ),
        Insert("store_versions", [version]),
        Insert("events", [job.event("store.created", version=1)]),
    )


async def _still_fits(store: StoreData, config: Record, products: Sequence[Record]) -> bool:
    """The owner may have approved something else during the checks."""
    settings = StoreConfig.model_validate(config["settings"])
    brand = await store.find_one("brand_profiles", APPROVED)
    return (
        brand is not None
        and brand_settings(brand) == settings.brand
        and not config_problems(settings, products)
    )


BUILD_STORE = JobKind(_run, _check)
