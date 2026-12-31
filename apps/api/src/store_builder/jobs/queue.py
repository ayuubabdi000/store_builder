"""Queues jobs and moves them through their states.

A worker holds a job through a claim that ends unless it is renewed. Every change that a worker
makes names its claim, so a worker that lost the job can no longer change it.
"""

import asyncio
from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from store_builder.core.database import (
    Change,
    ConditionFailed,
    DuplicateRecord,
    Hold,
    Insert,
    JobQueueData,
    LimitReached,
    Part,
    Record,
    StoreData,
    Take,
)
from store_builder.core.errors import AppError
from store_builder.core.events import EventType, new_event
from store_builder.credits.prices import ONE_PICTURE, WITH_PICTURES, WITHOUT_PLAN, price_of
from store_builder.credits.purses import NoCredits, NoPlan
from store_builder.jobs.services import Services
from store_builder.usage.limits import (
    COUNTED,
    NEEDS,
    NOTHING,
    Allowance,
    Needs,
    limit_reached,
    month_of,
    no_credits,
    no_plan,
    price_changed,
)

POINT_OF_NO_RETURN = "go_live"  # stopping during this step could leave a store half changed
UNLIMITED = 1_000_000_000
UNFINISHED = ["queued", "running", "waiting_for_approval"]
MAX_CLAIMS = 3  # a job that keeps stopping its worker is given up after this many


class ClaimLost(Exception):
    """Another worker has this job now, so this one must stop."""


class JobFailed(Exception):
    """Raised by a job for a failure it expects. The code must be in FAILURES."""

    def __init__(self, code: str) -> None:
        if code not in FAILURES:
            raise ValueError(f"{code} has no message for the owner")
        super().__init__(code)
        self.code = code


# code: (what happened, what to do next). Only the code is stored.
FAILURES = {
    "unexpected": ("Something went wrong on our side.", "Try again in a moment."),
    "worker_stopped": ("This work kept stopping before it finished.", "Try again in a moment."),
    "workflow_changed": (
        "Store Builder was updated while this was waiting, so it could not continue.",
        "Start it again.",
    ),
    "brief_changed": (
        "Your brief changed while this was running.",
        "Submit your brief, then start again.",
    ),
    "plan_not_confirmed": (
        "Your business plan is not confirmed.",
        "Confirm your business plan, then try again.",
    ),
    "model_unavailable": (
        "The AI service is off or too busy.",
        "Your work is saved. Try again in a few minutes.",
    ),
    "model_access": (
        "The AI service did not let Store Builder in.",
        "Check the address, key, and remaining allowance of the AI service, then try again.",
    ),
    "model_refused": (
        "The AI service would not work on this request.",
        "Change the wording of your brief, then try again.",
    ),
    "model_output_invalid": (
        "The AI did not give a usable answer after three tries.",
        "Try again. Adding more detail to your brief can help.",
    ),
    "search_unavailable": (
        "The product search service is off or too busy.",
        "Your work is saved. Try again in a few minutes, or use samples.",
    ),
    "search_access": (
        "The product search service did not let Store Builder in.",
        "Check the search service's key, then try again.",
    ),
    "search_credits": (
        "The product search service has no credits left.",
        "Add credits to that account, or use samples.",
    ),
    "photo_search_off": (
        "Photo search is not available yet.",
        "Search with words instead.",
    ),
    "listing_gone": (
        "That product is no longer offered.",
        "Choose another one.",
    ),
    "images_off": (
        "Pictures are not available right now.",
        "Your store can still go ahead with placeholders.",
    ),
    "seeing_off": (
        "Suggestions from photos are not available right now.",
        "Type the names yourself. Everything else works.",
    ),
    "photos_not_shared": (
        "Your photos are not shown to an AI.",
        "Allow it on the page “Your products”, or type the names yourself.",
    ),
    "seeing_unavailable": (
        "The AI that looks at photos is off or too busy.",
        "Try again in a few minutes, or type the names yourself.",
    ),
    "seeing_access": (
        "The AI that looks at photos did not let Store Builder in.",
        "Type the names yourself for now. The person who runs Store Builder can repair this.",
    ),
    "seeing_used_up": (
        "Today's looks at photos are used up, for all stores together.",
        "Try again after midnight UTC, or type the names yourself.",
    ),
    "seeing_refused": (
        "The AI would not look at these photos.",
        "Type the names yourself.",
    ),
    "image_unavailable": (
        "The picture service is off or too busy.",
        "Try again in a few minutes. Your store can still go ahead with placeholders.",
    ),
    "image_access": (
        "The picture service did not let Store Builder in.",
        "Check the address and token of the picture service, then try again.",
    ),
    "image_refused": (
        "The picture service would not work on this request.",
        "Describe the picture in another way, then try again.",
    ),
    "image_used_up": (
        "Today's free pictures are used up.",
        "Try again after midnight UTC. Your store can still go ahead with placeholders.",
    ),
    "image_unusable": (
        "No usable picture came back after three tries.",
        "Try again, or describe the picture in another way.",
    ),
    "some_images_missing": (
        "Some pictures could not be created.",
        "The others are ready to look at. Start again to create only the missing ones.",
    ),
    "image_place_gone": (
        "What this picture was for is no longer there.",
        "Refresh the page and choose again.",
    ),
    "not_approved": (
        "Your brand and products are not both approved.",
        "Approve your brand and your products, then try again.",
    ),
    "content_changed": (
        "Your brand or products changed while Store Builder was working on your store.",
        "Try again.",
    ),
    "sandbox_unavailable": (
        "The service that builds and checks stores is not running.",
        "Your brand and products are safe. Try again in a few minutes.",
    ),
    "checks_failed": (
        "Your store did not pass its checks, so nothing changed.",
        "Your brand and products are safe. Try again in a moment.",
    ),
    "change_failed": (
        "The change did not pass its checks after three tries, so your store stays as it was.",
        "Ask for it in other words, or for a smaller change.",
    ),
    "change_outdated": (
        "Your store changed while Store Builder was working on this.",
        "Nothing was lost. Ask for the change again.",
    ),
    "version_unusable": (
        "This version of your store could not be prepared, so nothing was published.",
        "Your work is safe. Try again, and contact support if it happens again.",
    ),
    "publish_unavailable": (
        "The hosting service is off or too busy.",
        "Your work is safe. Try again in a few minutes.",
    ),
    "publish_refused": (
        "The hosting service would not accept your store.",
        "Your work is safe. Try again, and contact support if it happens again.",
    ),
    "publish_build": (
        "The hosting service could not build your store.",
        "Your work is safe. Try again in a few minutes.",
    ),
    "publish_slow": (
        "We could not find out in time whether your store was built.",
        "Nothing changed for your shoppers. Try again in a few minutes.",
    ),
    "server_full": (
        "There is no room for another store at the moment.",
        "Your store is safe, and you can still use its private preview. Try again later.",
    ),
    "publish_test": (
        "The new version did not pass its test, so it did not go live.",
        "Your work is safe. Try again in a few minutes.",
    ),
    "brand_missing": (
        "Your store has no brand yet.",
        "Create your brand first, then add pictures.",
    ),
    "photo_rights": (
        "You have not confirmed that you may use this photo.",
        "Confirm it on the product's page first.",
    ),
    "photo_gone": (
        "The supplier's photo could not be copied.",
        "Try again, or create a picture instead.",
    ),
    "usage_limit": (
        "This work reached its limit for AI use.",
        "Start again with a shorter brief or fewer changes.",
    ),
}


async def unfinished_job(store: StoreData) -> Record | None:
    return await store.find_one("jobs", {"status": {"$in": UNFINISHED}})


def job_running(job: Record | None) -> AppError:
    return AppError(
        409,
        "job_running",
        "Store Builder is already working on this store.",
        "Wait for the current work to finish, or cancel it, then try again.",
        work_saved=True,
        job_id=str(job["_id"]) if job else None,
    )


async def enqueue(
    store: StoreData,
    kind: str,
    version: int,
    user_id: UUID,
    request: str | None = None,
    details: Record | None = None,
    job_id: UUID | None = None,
    together: Sequence[Part] = (),
    needs: Needs | None = None,
) -> Record:
    """Adds a job, unless the store already has an unfinished one (FR-012).

    `request` is what the owner wants, in their own words. `details` is anything else that
    this kind of job needs to know. `together` is saved with the job, or nothing is.
    """
    job: Record = {
        "_id": job_id or uuid4(),
        "kind": kind,
        "status": "queued",
        "workflow_version": version,
        "attempts": 0,
        "steps": [],
        "requested_by": user_id,
        "answer": {"change": request} if request else None,
        "input": details or {},
        "created_at": datetime.now(UTC),
    }
    event = new_event("job.queued", job_id=job["_id"], user_id=user_id, kind=kind)
    needs = needs or NEEDS.get(kind, NOTHING)
    taken = await _share(store, kind, needs)
    price = await _price(store, kind, needs, user_id)
    if kind in WITH_PICTURES:  # what was agreed: at most so many, and what each one costs
        most = taken.amounts["pictures"] if taken else needs.pictures
        each = (store.allowance.prices or {}).get(ONE_PICTURE, 0) if store.allowance else 0
        job["input"] = {**job["input"], "pictures": most, "each": each}
    if needs.photos:  # only what arrives is charged in the end
        each = (store.allowance.prices or {}).get(kind, 0) if store.allowance else 0
        job["input"] = {**job["input"], "photos": needs.photos, "each": each}
    if taken:
        job["reserved"] = {
            **{name: taken.amounts.get(name, 0) for name in COUNTED},
            "account_id": taken.account_id,
            "month": taken.month,
        }
        job["settled"] = False
        together = [taken, *together]
        if store.allowance.prices is not None and kind not in WITHOUT_PLAN:
            if price:
                job["reserved"] |= {"credits": price, "purses": []}
            held = Hold(taken.account_id, price, job["_id"], kind, user_id)
            together = [held, *together]
    try:
        await store.save_together(Insert("jobs", [job]), Insert("events", [event]), *together)
    except DuplicateRecord:
        raise job_running(await unfinished_job(store)) from None
    except LimitReached as reached:
        # The work that runs already is the better answer, also for a second click.
        if running := await unfinished_job(store):
            raise job_running(running) from None
        raise limit_reached(reached) from None
    except (NoPlan, NoCredits) as short:
        if running := await unfinished_job(store):
            raise job_running(running) from None
        if isinstance(short, NoPlan):
            raise no_plan(helper=user_id != store.allowance.account_id) from None
        raise no_credits(short, helper=user_id != store.allowance.account_id) from None
    return job


async def _price(store: StoreData, kind: str, needs: Needs, user_id: UUID) -> int:
    """What this costs in credits. Nothing before their day, and nothing for the operator."""
    allowance: Allowance | None = store.allowance
    if allowance is None or allowance.prices is None:
        return 0
    if allowance.needs_plan and kind not in WITHOUT_PLAN:
        if running := await unfinished_job(store):
            raise job_running(running)
        raise no_plan(helper=user_id != allowance.account_id)
    price = price_of(kind, needs.photos or needs.pictures, allowance.prices)
    if price and price != allowance.agreed:
        if running := await unfinished_job(store):
            raise job_running(running)
        raise price_changed()
    return price


async def _share(store: StoreData, kind: str, needs: Needs) -> Take | None:
    """What this work takes from the owner's month. None if nothing is limited or needed."""
    allowance: Allowance | None = store.allowance
    publishes = kind == "publish_store"
    if allowance is None or (needs == NOTHING and not publishes):
        return None
    month = month_of(datetime.now(UTC))
    amounts = {"ai": needs.ai, "searches": needs.searches, "pictures": needs.pictures}
    if allowance.prices is not None:  # it is still counted, but only credits limit it
        limits = {**allowance.limits, **dict.fromkeys(COUNTED, UNLIMITED)}
        return Take(allowance.account_id, month, amounts, limits, publishes)
    if needs.searches:
        # Fewer searches still give a result, so what is left is enough.
        left = allowance.limits["searches"] - await store.used("searches", allowance, month)
        amounts["searches"] = max(needs.least, min(needs.searches, left))
    if kind in WITH_PICTURES:  # a store with fewer pictures is better than none
        left = allowance.limits["pictures"] - await store.used("pictures", allowance, month)
        amounts["pictures"] = max(0, min(needs.pictures, left))
    return Take(allowance.account_id, month, amounts, allowance.limits, publishes)


async def resume(
    store: StoreData, job_id: UUID, user_id: UUID, waiting_for: str, answer: Record
) -> Record:
    """Gives a waiting job the owner's answer and queues it again.

    The answer keeps the key of the pause it belongs to, so it can never answer a later one.
    """
    waiting = {"_id": job_id, "status": "waiting_for_approval", "waiting_for": waiting_for}
    current = await store.find_one("jobs", waiting) or {}
    key = current.get("waiting_key")
    job = await store.update_one(
        "jobs",
        {**waiting, "waiting_key": key},
        {
            "$set": {
                "status": "queued",
                "waiting_for": None,
                "waiting_key": None,
                "questions": [],
                "answer": {**answer, "key": key},
                "attempts": 0,
            }
        },
        event=new_event("job.resumed", job_id=job_id, user_id=user_id),
    )
    if job is None:
        raise AppError(
            409,
            "job_not_waiting",
            "This work is not waiting for an answer.",
            "Refresh the page to see where it is.",
            work_saved=True,
        )
    return job


async def cancel(store: StoreData, job_id: UUID, user_id: UUID) -> Record:
    """Stops a job for good. A worker that holds it can save nothing more."""
    job = await store.update_one(
        "jobs",
        {
            "_id": job_id,
            "status": {"$in": UNFINISHED},
            "steps.name": {"$ne": POINT_OF_NO_RETURN},
        },
        {
            "$set": {
                "status": "cancelled",
                "finished_at": datetime.now(UTC),
                "waiting_for": None,
                "waiting_key": None,
                "questions": [],
                "claim_id": None,
                "claimed_until": None,
            }
        },
        event=new_event("job.cancelled", job_id=job_id, user_id=user_id),
    )
    if job is None:
        if await store.find_one("jobs", {"_id": job_id, "status": {"$in": UNFINISHED}}):
            raise AppError(
                409,
                "too_late",
                "Your store is going live right now, so this can no longer be stopped.",
                "Wait a moment to see the result.",
                work_saved=True,
            )
        raise AppError(
            409,
            "job_finished",
            "This work has already finished.",
            "Refresh the page to see the result.",
            work_saved=True,
        )
    await store.settle(job_id)
    await store.forget_progress(job_id)
    return job


class ClaimedJob:
    """One job held by this worker, with access to its store only."""

    def __init__(
        self,
        store: StoreData,
        record: Record,
        lease: timedelta,
        services: Services | None = None,
    ) -> None:
        self.store = store
        self.id: UUID = record["_id"]
        self.kind: str = record["kind"]
        self.workflow_version: int = record.get("workflow_version", 0)
        self.requested_by: UUID | None = record.get("requested_by")
        self.answer: Record | None = record.get("answer")
        self.input: Record = record.get("input", {})
        self.lease = lease
        self._services = services
        self.usage: Record = dict(record.get("usage", {}))
        self._searches: float = record.get("reserved", {}).get("searches", float("inf"))
        self._leave = 0  # marketplace calls that are kept for later
        self._handoffs: list[Record] = list(record.get("handoffs", []))
        self._claim_id: UUID = record["claim_id"]
        self._steps: list[Record] = list(record.get("steps", []))
        self._saving = asyncio.Lock()  # steps can run side by side

    @property
    def log_fields(self) -> dict[str, Any]:
        return {
            "job_id": self.id,
            "store_id": self.store.store_id,
            "user_id": self.requested_by,
            "kind": self.kind,
        }

    @property
    def services(self) -> Services:
        if self._services is None:
            raise RuntimeError("this worker was started without services")
        return self._services

    @property
    def _mine(self) -> Record:
        return {"_id": self.id, "status": "running", "claim_id": self._claim_id}

    async def _change(self, fields: Record, event: Record | None = None) -> None:
        if await self.store.update_one("jobs", self._mine, {"$set": fields}, event=event) is None:
            raise ClaimLost(str(self.id))

    async def save(
        self, collection: str, query: Record, update: Record, *, event: Record | None = None
    ) -> Record | None:
        """Changes a store record, but only while this worker still holds the job."""
        held = {"$set": {"claimed_until": datetime.now(UTC) + self.lease}}
        try:
            return await self.store.update_one(
                collection, query, update, event=event, only_with=("jobs", self._mine, held)
            )
        except ConditionFailed:
            raise ClaimLost(str(self.id)) from None

    async def insert(
        self, collection: str, record: Record, *, first: tuple[Record, Record] | None = None
    ) -> None:
        """Adds a store record, but only while this worker still holds the job."""
        held = {"$set": {"claimed_until": datetime.now(UTC) + self.lease}}
        try:
            await self.store.insert(
                collection, record, first=first, only_with=("jobs", self._mine, held)
            )
        except ConditionFailed:
            raise ClaimLost(str(self.id)) from None

    async def save_together(self, *parts: Part) -> None:
        """Saves every part or none, but only while this worker still holds the job."""
        held = {"$set": {"claimed_until": datetime.now(UTC) + self.lease}}
        try:
            await self.store.save_together(Change("jobs", self._mine, held, required=True), *parts)
        except ConditionFailed:
            raise ClaimLost(str(self.id)) from None

    async def set_plan(self, plan: Record) -> None:
        await self._change({"plan": plan})

    async def add_usage(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        agent: str = "",
        seconds: float = 0.0,
        again: bool = False,
    ) -> None:
        """`again` is an answer that had to be asked for once more, because one before was wrong."""
        async with self._saving:
            old = self.usage
            agents = dict(old.get("agents", {}))
            if agent:
                new = {
                    "answers": 1,
                    "again": int(again),
                    "input": input_tokens,
                    "output": output_tokens,
                    "tenths": round(seconds * 10),  # of a second
                }
                before = agents.get(agent, {})
                agents[agent] = {name: before.get(name, 0) + new[name] for name in new}
            usage = {
                **old,
                "model": model,
                "calls": old.get("calls", 0) + 1,
                "input_tokens": old.get("input_tokens", 0) + input_tokens,
                "output_tokens": old.get("output_tokens", 0) + output_tokens,
                **({"agents": agents} if agents else {}),
            }
            await self._change({"usage": usage})
            self.usage = usage

    @contextmanager
    def leaving_searches(self, count: int) -> Iterator[None]:
        """So many marketplace calls stay for what comes afterwards."""
        self._leave = count
        try:
            yield
        finally:
            self._leave = 0

    async def may_search(self) -> bool:
        """Counts one marketplace call before it is made. False once the limit is reached."""
        async with self._saving:
            done = self.usage.get("searches", 0)
            if done >= min(self.services.search_limit, self._searches) - self._leave:
                return False
            usage = {**self.usage, "searches": done + 1}
            await self._change({"usage": usage})
            self.usage = usage
            return True

    async def add_image(self, model: str, seconds: float) -> None:
        async with self._saving:
            old = self.usage
            usage = {
                **old,
                "image_model": model,
                "images": old.get("images", 0) + 1,
                "image_seconds": round(old.get("image_seconds", 0) + seconds, 1),
            }
            await self._change({"usage": usage})
            self.usage = usage

    async def add_photo(self) -> None:
        """One suggestion for a photo has arrived. Only these are charged (012, FR-1121)."""
        async with self._saving:
            usage = {**self.usage, "photos": self.usage.get("photos", 0) + 1}
            await self._change({"usage": usage})
            self.usage = usage

    async def add_handoff(self, handoff: Record) -> None:
        """Safe to repeat: a handoff with the same ID is saved once."""
        async with self._saving:
            if any(h["handoff_id"] == handoff["handoff_id"] for h in self._handoffs):
                return
            handoffs = [*self._handoffs, handoff]
            about = {key: handoff[key] for key in ("artifact", "revision", "status")}
            await self._change({"handoffs": handoffs}, self.event("agent.handoff", **about))
            self._handoffs = handoffs

    def event(self, event_type: EventType, /, **details: Any) -> Record:
        return new_event(event_type, job_id=self.id, user_id=self.requested_by, **details)

    async def renew(self) -> None:
        await self._change({"claimed_until": datetime.now(UTC) + self.lease})

    @asynccontextmanager
    async def step(self, name: str) -> AsyncIterator[None]:
        """Shows the owner what is happening. Its body may run again after a restart."""
        await self._mark(name, "running", "job.step_started")
        try:
            yield
        except ClaimLost:
            raise
        except Exception:
            await self._mark(name, "failed", "job.step_failed")
            raise
        await self._mark(name, "done", "job.step_finished")

    async def _mark(self, name: str, status: str, event: EventType) -> None:
        async with self._saving:
            now = datetime.now(UTC)
            old = next((s for s in self._steps if s["name"] == name), None)
            step = {**(old or {"name": name, "runs": 0}), "status": status}
            if status == "running":
                step.update(runs=step["runs"] + 1, started_at=now, finished_at=None)
            else:
                step["finished_at"] = now
            steps = [step if s["name"] == name else s for s in self._steps]
            if old is None:
                steps.append(step)
            await self._change({"steps": steps}, self.event(event, step=name, run=step["runs"]))
            self._steps = steps

    async def succeed(self) -> None:
        # A step whose worker stopped just before writing down its end is not run again.
        now = datetime.now(UTC)
        ended = {"status": "done", "finished_at": now}
        steps = [{**s, **ended} if s["status"] == "running" else s for s in self._steps]
        await self._finish("succeeded", None, self.event("job.succeeded"), steps=steps)

    async def fail(self, code: str) -> None:
        await self._finish("failed", code, self.event("job.failed", code=code))

    async def _finish(self, status: str, code: str | None, event: Record, **more: Any) -> None:
        fields = {"status": status, "error_code": code, "finished_at": datetime.now(UTC), **more}
        await self._change({**fields, "claim_id": None, "claimed_until": None}, event)
        await self.store.settle(self.id)

    async def wait_for(self, question: str, key: str, questions: list[str]) -> None:
        """Pauses until the owner answers. No worker is used in the meantime."""
        fields = {
            "status": "waiting_for_approval",
            "waiting_for": question,
            "waiting_key": key,
            "questions": questions,
            "answer": None,
        }
        event = self.event("job.waiting", waiting_for=question)
        await self._change({**fields, "claim_id": None, "claimed_until": None}, event)

    async def release(self) -> None:
        """Gives the job back at once when this worker is told to stop."""
        fields = {"status": "queued", "claim_id": None, "claimed_until": None, "attempts": 0}
        await self._change(fields, self.event("job.released"))


async def claim_next(
    queue: JobQueueData, lease: timedelta, services: Services | None = None
) -> ClaimedJob | None:
    """Takes the oldest job that is queued, or whose worker stopped renewing its claim."""
    now = datetime.now(UTC)
    abandoned: Record = {"status": "running", "claimed_until": {"$lt": now}}
    while given_up := await queue.take_next(
        {**abandoned, "attempts": {"$gte": MAX_CLAIMS}},
        {
            "$set": {
                "status": "failed",
                "error_code": "worker_stopped",
                "finished_at": now,
                "claim_id": None,
                "claimed_until": None,
            }
        },
        lambda job: new_event(
            "job.failed", job_id=job["_id"], user_id=job.get("requested_by"), code="worker_stopped"
        ),
    ):
        store, job = given_up
        await store.settle(job["_id"])
        await store.forget_progress(job["_id"])
    taken = await queue.take_next(
        {"$or": [{"status": "queued"}, {**abandoned, "attempts": {"$lt": MAX_CLAIMS}}]},
        {
            "$set": {"status": "running", "claim_id": uuid4(), "claimed_until": now + lease},
            "$inc": {"attempts": 1},
        },
        lambda job: new_event(
            "job.claimed",
            job_id=job["_id"],
            user_id=job.get("requested_by"),
            attempt=job["attempts"],
        ),
    )
    return ClaimedJob(*taken, lease, services) if taken else None
