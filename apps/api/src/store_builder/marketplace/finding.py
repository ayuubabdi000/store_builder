"""Runs marketplace searches for a job, within its limits, and keeps the results.

Kept results let a restarted job go on without paying for the same search again.
"""

import asyncio
import hashlib
import json
import logging
from collections.abc import Awaitable, Callable, Iterable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from store_builder.core.database import Insert, Record
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.marketplace.base import (
    MARKETPLACES,
    Candidate,
    Listing,
    ListingGone,
    Marketplace,
    SearchPhoto,
    SearchRefused,
    SearchUnavailable,
)
from store_builder.sourcing.ranking import fit_at

logger = logging.getLogger(__name__)
ATTEMPTS = 3
KEEP = timedelta(days=7)
SAME = timedelta(hours=24)  # so long an answer is used again for the same search


class LimitReached(Exception):
    """This job may not search any more."""


async def _call[T](job: ClaimedJob, act: Callable[[], Awaitable[T]]) -> T:
    for attempt in range(1, ATTEMPTS + 1):
        if not await job.may_search():
            raise LimitReached
        try:
            answer = await act()
        except ListingGone:
            await _count(job)  # this answer is paid for, too
            raise
        except SearchRefused as refused:
            raise JobFailed(refused.code) from refused
        except SearchUnavailable as problem:
            logger.warning("search unavailable", extra={**job.log_fields, "reason": str(problem)})
            if attempt < ATTEMPTS:
                await asyncio.sleep(job.services.retry_delay(attempt))
        else:
            await _count(job)
            return answer
    raise JobFailed("search_unavailable")


async def _count(job: ClaimedJob) -> None:
    if job.services.answers:
        await job.services.answers.count("searches", datetime.now(UTC))


def _name(job: ClaimedJob, *about: object) -> bytes:
    """The fingerprint of a search. It holds no owner and no store, and nobody can read it back."""
    given = json.dumps([job.services.marketplace.name, *about])
    return hashlib.sha256(given.encode()).digest()


def _placed(found: list[Candidate]) -> list[Candidate]:
    """With what the marketplace's own order says about how well each one fits."""
    return [
        one.model_copy(update={"fit": fit_at(position, paid=one.paid_place)})
        for position, one in enumerate(found)
    ]


def _only(verified: bool, ready: bool) -> dict[str, bool]:
    return {name: True for name, on in (("verified", verified), ("ready", ready)) if on}


def _wanted(found: list[Candidate], verified: bool, ready: bool) -> list[Candidate]:
    """What is not known is no yes, also if the service sent it all the same."""
    return [
        one
        for one in found
        if (one.facts.verified or not verified) and (one.facts.ready_to_ship or not ready)
    ]


async def search_text(
    job: ClaimedJob,
    words: str,
    max_quantity: int | None,
    marketplaces: Iterable[Marketplace] = MARKETPLACES,
    *,
    verified: bool = False,
    ready: bool = False,
) -> list[Candidate]:
    """Searches the marketplaces side by side. Works while at least one of them answers.

    The same search within a day is not paid for twice, whoever asks (FR-1020).
    """
    only = _only(verified, ready)
    # 1688 says neither of the two about its products.
    places = [place for place in marketplaces if not only or place == "alibaba"]
    search, answers = job.services.marketplace.search_text, job.services.answers
    plain = " ".join(words.casefold().split())

    async def one(place: Marketplace) -> list[Candidate]:
        name = _name(job, place, plain, max_quantity, sorted(only))
        kept = await answers.kept(name, datetime.now(UTC)) if answers else None
        if kept is not None:
            return [Candidate.model_validate(item) for item in kept]
        found = await _call(job, lambda: search(place, words, max_quantity, **only))
        found = _wanted(_placed(found), verified, ready)
        if answers:
            until = datetime.now(UTC) + SAME
            await answers.keep(name, [item.model_dump(mode="json") for item in found], until)
        return found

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
    job: ClaimedJob,
    photo: SearchPhoto,
    max_quantity: int | None,
    places: Iterable[Marketplace],
    *,
    verified: bool = False,
    ready: bool = False,
) -> list[Candidate]:
    """Alibaba finds similar photos. The titles of the best ones are then looked for on 1688."""
    search, only = job.services.marketplace.search_image, _only(verified, ready)
    similar = await _call(job, lambda: search("alibaba", photo, max_quantity, **only)) or []
    similar = _wanted(_placed(similar), verified, ready)
    wanted = {place for place in places if not only or place == "alibaba"}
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
    """With what the search already knew about its supplier."""
    details = job.services.marketplace.get_details
    try:
        found = await _call(job, lambda: details(candidate.marketplace, candidate.listing_id))
    except ListingGone:
        return None
    if found is None:
        return None
    facts = found.facts.or_else(candidate.facts)
    return found.model_copy(update={"facts": facts, "fit": candidate.fit})


async def keep(job: ClaimedJob, found: Iterable[Candidate], group: str = "") -> None:
    """Saves results, all of them or none, because a restarted job takes them for the whole search.

    `group` is the plan's category that they were found for.
    """
    now = datetime.now(UTC)
    records: dict[UUID, Record] = {}
    for position, item in enumerate(found):
        record_id = uuid5(NAMESPACE_URL, f"{job.id}/{item.marketplace}/{item.listing_id}")
        records.setdefault(
            record_id,
            {
                "_id": record_id,
                "job_id": job.id,
                "marketplace": item.marketplace,
                "listing_id": item.listing_id,
                "details": {
                    "candidate": item.model_dump(mode="json"),
                    "group": group,
                    "position": position,
                    "provider": job.services.marketplace.name,
                },
                "expires_at": now + KEEP,
                "created_at": now,
            },
        )
    # Kept before, just before a restart or for another category.
    query = {"_id": {"$in": list(records)}}
    for old in await job.store.find("product_candidates", query, limit=len(records) or 1):
        del records[old["_id"]]
    if records:
        await job.save_together(Insert("product_candidates", list(records.values())))


async def all_kept(job: ClaimedJob) -> dict[str, Candidate]:
    """Everything that this job has found, for every category, by marketplace and listing."""
    records = await job.store.find("product_candidates", {"job_id": job.id}, limit=1000)
    found = [Candidate.model_validate(one["details"]["candidate"]) for one in records]
    return {f"{one.marketplace}/{one.listing_id}": one for one in found}


async def kept(job: ClaimedJob, group: str) -> list[Candidate]:
    query: dict[str, Any] = {"job_id": job.id, "details.group": group}
    records = await job.store.find(
        "product_candidates", query, sort=[("details.position", 1), ("_id", 1)], limit=200
    )
    return [Candidate.model_validate(r["details"]["candidate"]) for r in records]
