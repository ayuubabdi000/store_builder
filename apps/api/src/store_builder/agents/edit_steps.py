"""Changing how a store looks: design, code, checks, and a change to look at (FR-025 to FR-028).

The same steps give a new store its own design (FR-049). Nothing here changes a store. A change
that passed its checks waits until its owner accepts it, in workspaces/changes.py.
"""

import logging
import re
from datetime import UTC, datetime
from functools import partial
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from store_builder.agents.code import run_code
from store_builder.agents.design import DesignAnswer, run_design
from store_builder.agents.schemas import DesignSpec, notice_of
from store_builder.agents.tools import Toolbox
from store_builder.commerce.storefront_routes import APPROVED, approved_products
from store_builder.commerce.versions import (
    Change,
    Files,
    VersionError,
    change_source,
    checksum,
    newest_source,
)
from store_builder.core.database import Insert, Record, StoreData
from store_builder.core.errors import AppError
from store_builder.core.events import record_event
from store_builder.jobs.kinds import JobKind, Waiting
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.sandbox.checks import CheckResult, check_store, passed
from store_builder.sandbox.code_policy import code_problems
from store_builder.sandbox.file_policy import path_problem, size_problems
from store_builder.sandbox.pages import open_pages
from store_builder.sandbox.provider import SandboxUnavailable
from store_builder.sandbox.proxy import read_catalog

logger = logging.getLogger(__name__)
CHANGES = "change_requests"
QUESTION = "answer_questions"
SHARED_STYLES, OWN_STYLES = "src/styles/globals.css", "src/styles/store.css"
READABLE = re.compile(r"src/(?:components|sections|styles|app|lib)/[\w./\[\]-]+\.(?:tsx|ts|css)")


def change_id(job_id: UUID) -> UUID:
    return uuid5(NAMESPACE_URL, f"{job_id}/change")


class Workshop:
    """One store's source while a change to it is made, and the only tools that reach it."""

    def __init__(self, job: ClaimedJob, commit: str, config: Record, files: Files) -> None:
        self._job, self._commit, self._config = job, commit, config
        self._files = files
        self.change: Change | None = None  # the last one that was checked
        self.results: list[CheckResult] = []

    async def _brand(self) -> Record | None:
        return await self._job.store.find_one("brand_profiles", APPROVED)

    async def _settings(self) -> Record:
        return dict(self._config["settings"])

    async def _list(self) -> list[str]:
        return sorted(path for path in self._files if READABLE.fullmatch(path))

    async def _read(self, path: str) -> str:
        if path not in await self._list():
            raise ValueError("no such file")
        return self._files[path].decode()

    async def _write(self, path: str, text: str) -> list[str]:
        """Checks one file. Nothing is saved before the complete change is checked."""
        if problem := path_problem(path):
            denied = self._job.event(
                "tool.denied", agent="code", tool="write_file", path=path[:120]
            )
            await record_event(self._job.store, denied)
            return [problem]
        if path == SHARED_STYLES:  # copying it makes answers long, and later updates difficult
            return [f"{path}: leave it as it is. Write the rules that differ in {OWN_STYLES}."]
        names = [product["name"] for product in await approved_products(self._job.store)]
        return code_problems({path: text}, names)

    async def _check(self, files: dict[str, str]) -> list[str]:
        if problems := size_problems(files):
            return problems
        try:
            change = await change_source(self._commit, self._config["settings"], self._files, files)
        except VersionError as problem:
            return [f"files: {problem}"]
        if not change.diff:
            return ["files: they are the same as before."]
        self.change, self.results = change, []
        async with self._job.step("check_change"):
            await self._run_checks(change.files)
        return [text for result in self.results for text in result.problems]

    async def _run_checks(self, files: Files) -> None:
        job = self._job
        if job.services.sandboxes is None:
            raise JobFailed("sandbox_unavailable")
        try:
            self.results = await check_store(job.services.sandboxes, files)
            if passed(self.results):
                public_id = (await job.store.about())["public_id"]
                read = partial(read_catalog, job.store, public_id)
                settings = self._config["settings"]
                self.results.append(
                    await open_pages(
                        job.services.sandboxes,
                        files,
                        public_id,
                        read,
                        await self._pages(),
                        notice_of(settings.get("language", "en"), settings.get("real", False)),
                    )
                )
        except SandboxUnavailable as problem:
            logger.warning("no sandbox", extra={**job.log_fields, "reason": str(problem)})
            raise JobFailed("sandbox_unavailable") from problem
        await job.save_together(
            Insert("events", [job.event("store.checked", checks=self.summary())])
        )

    async def _pages(self) -> list[str]:
        """One page of each kind."""
        products = await approved_products(self._job.store)
        collections = self._config["settings"]["collections"]
        return [
            "/",
            "/products",
            *(f"/products/{product['slug']}" for product in products[:1]),
            *(f"/collections/{one['slug']}" for one in collections[:1]),
            "/about",
            "/cart",
            "/checkout",
        ]

    def summary(self) -> list[Record]:
        return [
            {"name": r.name, "passed": r.passed, "problems": r.problems, "seconds": r.seconds}
            for r in self.results
        ]

    def designer(self) -> Toolbox:
        tools: dict[str, Any] = {"read_brand": self._brand, "read_config": self._settings}
        return Toolbox("design", self._job, {**tools, **self._files_only()})

    def coder(self) -> Toolbox:
        tools: dict[str, Any] = {"write_file": self._write, "run_checks": self._check}
        return Toolbox("code", self._job, {**tools, **self._files_only()})

    def _files_only(self) -> dict[str, Any]:
        return {"list_files": self._list, "read_file": self._read}


async def _update(job: ClaimedJob, status: str, **fields: Any) -> None:
    mine = {"_id": change_id(job.id), "status": {"$in": ["generating", "checking"]}}
    await job.save(CHANGES, mine, {"$set": {"status": status, **fields}})


async def _begin(
    job: ClaimedJob, request: str, base_version_id: UUID | None, commit: str, config_id: UUID
) -> Record:
    record: Record = {
        "_id": change_id(job.id),
        "job_id": job.id,
        "base_version_id": base_version_id,
        "request": request[:500],
        "status": "generating",
        "summary": "",
        "notes": [],
        "design": None,
        "check_results": [],
        "diff": "",
        "storefront_commit": commit,
        "config_id": config_id,
        "patch": "",
        "checksum": "",
        "created_at": datetime.now(UTC),
        "decided_at": None,
    }
    await job.insert(CHANGES, record)
    return record


async def _make(
    job: ClaimedJob, record: Record, config: Record, files: Files, answer: str | None
) -> DesignAnswer | None:
    """Leaves the change in its final state. Returns the question, if the agent has one."""
    workshop = Workshop(job, record["storefront_commit"], config, files)
    if record["design"]:
        design = DesignSpec.model_validate(record["design"])  # made before a restart
    else:
        async with job.step("design_change"):
            made = await run_design(job, workshop.designer(), record["request"], answer)
        if isinstance(made, DesignAnswer):
            if made.question:
                return made
            await _update(job, "refused", summary=made.refusal)
            return None
        design = made
        await _update(job, "checking", design=design.model_dump())
    try:
        async with job.step("write_change"):
            code = await run_code(job, workshop.coder(), record["request"], design)
    except JobFailed:
        # The owner sees which check failed (FR-028).
        await _update(job, "failed", check_results=workshop.summary())
        raise
    change = workshop.change
    if not code.files or change is None:
        reason = " ".join(code.unmet_checks)[:1000]
        await _update(job, "no_change", summary=reason)
        return None
    await _update(
        job,
        "ready",
        summary=code.summary,
        notes=code.unmet_checks,
        check_results=workshop.summary(),
        diff=change.diff,
        patch=change.patch,
        checksum=checksum(change.files),
    )
    return None


async def _check_edit(store: StoreData) -> None:
    if (await store.about()).get("current_version_id") is None:
        raise AppError(
            409,
            "store_missing",
            "Your store is not created yet.",
            "Create it first.",
            work_saved=True,
        )


async def _run_edit(job: ClaimedJob) -> Waiting | None:
    store = job.store
    version_id = (await store.about()).get("current_version_id")
    version = await store.find_one("store_versions", {"_id": version_id})
    config = version and await store.find_one("store_configs", {"_id": version["config_id"]})
    if version is None or config is None:
        raise JobFailed("version_unusable")
    try:
        commit, files = await newest_source(
            config["settings"], version["storefront_commit"], version["patch"]
        )
    except VersionError as problem:
        logger.warning("version unusable", extra={**job.log_fields, "reason": str(problem)})
        raise JobFailed("version_unusable") from problem
    record = await store.find_one(CHANGES, {"_id": change_id(job.id)})
    given = job.answer or {}
    if record is None:
        record = await _begin(job, given.get("change", ""), version_id, commit, config["_id"])
    if record["status"] not in ("generating", "checking"):
        return None  # saved just before a restart
    if (record["base_version_id"], record["storefront_commit"]) != (version_id, commit):
        raise JobFailed("change_outdated")
    answers = given.get("answers")
    asked = await _make(job, record, config, files, answers[0] if answers else None)
    if asked and asked.question:
        return Waiting(QUESTION, key="design", questions=[asked.question])
    return None


async def design_new_store(
    job: ClaimedJob, commit: str, config: Record, files: Files
) -> Record | None:
    """The change that gives a new store its own design, or None to keep the standard one."""
    record = await job.store.find_one(CHANGES, {"_id": change_id(job.id)})
    if record is None:
        record = await _begin(job, "", None, commit, config["_id"])
    if record["status"] in ("generating", "checking"):
        try:
            if record["storefront_commit"] == commit:
                await _make(job, record, config, files, None)
        except JobFailed as failure:
            logger.warning("standard design kept", extra={**job.log_fields, "reason": failure.code})
            await _update(job, "failed")
        record = await job.store.find_one(CHANGES, {"_id": record["_id"]}) or record
    return record if record["status"] in ("ready", "accepted") else None


EDIT_STORE = JobKind(_run_edit, _check_edit, takes_request=True, needs_request=True)
