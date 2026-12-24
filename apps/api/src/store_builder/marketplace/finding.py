"""Runs marketplace searches for a job, within its limits, and keeps the results.

Kept results let a restarted job go on without paying for the same search again.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from store_builder.core.database import DuplicateRecord, Record
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.marketplace.base import (
    MARKETPLACES,
    Candidate,
    Listing,
    Marketplace,
    SearchPhoto,
    SearchRefused,
    SearchUnavailable,
)

logger = logging.getLogger(__name__)
ATTEMPTS = 3
KEEP = timedelta(days=7)


class LimitReached(Exception):
    """This job may not search any more."""


async def _call[T](job: ClaimedJob, act: Callable[[], Awaitable[T]]) -> T:
    for attempt in range(1, ATTEMPTS + 1):
        if not await job.may_search():
            raise LimitReached
        try:
            return await act()
        except SearchRefused as refused:
            raise JobFailed(refused.code) from refused
        except SearchUnavailable as problem:
            logger.warning("search unavailable", extra={**job.log_fields, "reason": str(problem)})
            if attempt < ATTEMPTS:
                await asyncio.sleep(job.services.retry_delay(attempt))
    raise JobFailed("search_unavailable")


async def search_text(
    job: ClaimedJob,
    words: str,
    max_quantity: int | None,
    marketplaces: Iterable[Marketplace] = MARKETPLACES,
) -> list[Candidate]:
    """Searches the marketplaces side by side. Works while at least one of them answers."""
    places = list(marketplaces)
    search = job.services.marketplace.search_text

    async def one(place: Marketplace) -> list[Candidate]:
        return await _call(job, lambda: search(place, words, max_quantity))

    results = await asyncio.gather(*(one(place) for place in places), return_exceptions=True)
    found = [r for r in results if not isinstance(r, BaseException)]
    problems = [r for r in results if isinstance(r, BaseException)]
    for problem in problems:
        if not isinstance(problem, JobFailed | LimitReached):
            raise problem
    if problems and not found:
        raise problems[0]
    # Taken in turns, so that the first results come from every marketplace.
    longest = max((len(r) for r in found), default=0)
    return [r[i] for i in range(longest) for r in found if i < len(r)]


async def search_image(
    job: ClaimedJob, photo: SearchPhoto, max_quantity: int | None, places: Iterable[Marketplace]
) -> list[Candidate]:
    """Alibaba finds similar photos. The titles of the best ones are then looked for on 1688."""
    search = job.services.marketplace.search_image
    similar = await _call(job, lambda: search("alibaba", photo, max_quantity)) or []
    wanted = set(places)
    found = [c for c in similar if c.marketplace in wanted]
    if "1688" in wanted:
        for title in dict.fromkeys(" ".join(c.title.split()[:6]) for c in similar[:2]):
            try:
                found += await search_text(job, title, max_quantity, ["1688"])
            except LimitReached:
                break
            except JobFailed:
                if not found:
                    raise
    return found


async def get_details(job: ClaimedJob, candidate: Candidate) -> Listing | None:
    details = job.services.marketplace.get_details
    return await _call(job, lambda: details(candidate.marketplace, candidate.listing_id))


async def keep(job: ClaimedJob, found: Iterable[Candidate], group: str = "") -> None:
    """Saves results. `group` is the plan's category that they were found for."""
    now = datetime.now(UTC)
    for position, item in enumerate(found):
        key = f"{job.id}/{item.marketplace}/{item.listing_id}"
        record: Record = {
            "_id": uuid5(NAMESPACE_URL, key),
            "job_id": job.id,
            "marketplace": item.marketplace,
            "listing_id": item.listing_id,
            "details": {
                "candidate": item.model_dump(),
                "group": group,
                "position": position,
                "provider": job.services.marketplace.name,
            },
            "expires_at": now + KEEP,
            "created_at": now,
        }
        try:
            await job.insert("product_candidates", record)
        except DuplicateRecord:
            pass  # kept before, just before a restart or for another category


async def kept(job: ClaimedJob, group: str) -> list[Candidate]:
    query: dict[str, Any] = {"job_id": job.id, "details.group": group}
    records = await job.store.find(
        "product_candidates", query, sort=[("details.position", 1), ("_id", 1)], limit=200
    )
    return [Candidate.model_validate(r["details"]["candidate"]) for r in records]
