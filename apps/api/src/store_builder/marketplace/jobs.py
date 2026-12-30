"""The background work behind the product search page."""

from datetime import UTC, datetime, timedelta

from store_builder.agents.product import add_found_product
from store_builder.commerce.products import confirmed_plan
from store_builder.core.database import Change, StoreData
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.marketplace import finding
from store_builder.marketplace.base import Candidate, SearchPhoto
from store_builder.marketplace.catalog import Rates, convert
from store_builder.marketplace.fake import NAME as FAKE
from store_builder.marketplace.photos import new_token
from store_builder.sourcing.ranking import ranked
from store_builder.sourcing.rates import rates_now

LINK_WORKS = timedelta(minutes=15)


async def _check(store: StoreData) -> None:
    await confirmed_plan(store)


async def _search(job: ClaimedJob) -> None:
    async with job.step("search"):
        wanted = job.input
        if await job.store.find_one("product_candidates", {"job_id": job.id}):
            return  # already saved, just before a restart
        only = {
            "verified": bool(wanted.get("only_verified")),
            "ready": bool(wanted.get("only_ready")),
        }
        try:
            if wanted.get("by_photo"):
                photo = await _photo(job)
                found = await finding.search_image(
                    job, photo, wanted["max_quantity"], wanted["marketplaces"], **only
                )
            else:
                found = await finding.search_text(
                    job, wanted["words"], wanted["max_quantity"], wanted["marketplaces"], **only
                )
        except finding.LimitReached:
            raise JobFailed("search_unavailable") from None
        rates = await rates_now(job.store.rates)
        await finding.keep(job, ranked(c for c in found if _fits(c, job, rates))[:60])


def _fits(item: Candidate, job: ClaimedJob, rates: Rates) -> bool:
    if item.price_minor is None:
        return False
    highest = job.input["highest_price_minor"]
    price = convert(item.price_minor, item.currency, job.input["currency"], rates)
    return highest is None or (price is not None and price <= highest)


async def _photo(job: ClaimedJob) -> SearchPhoto:
    record = await job.store.find_one("search_photos", {"job_id": job.id})
    if record is None:
        raise JobFailed("photo_search_off")
    if job.services.marketplace.name == FAKE:
        return SearchPhoto(record["data"])
    if not job.services.public_api_url.startswith("https://"):
        raise JobFailed("photo_search_off")
    token, token_hash = new_token()
    until = datetime.now(UTC) + LINK_WORKS
    link = {"$set": {"token_hash": token_hash, "link_expires_at": until}}
    await job.save_together(Change("search_photos", {"_id": record["_id"]}, link))
    address = job.services.public_api_url.rstrip("/")
    return SearchPhoto(record["data"], f"{address}/api/v1/search-photos/{token}")


async def _add(job: ClaimedJob) -> None:
    async with job.step("add_product"):
        candidate = Candidate.model_validate(job.input["candidate"])
        await add_found_product(job, candidate, job.input["category"])


SEARCH_PRODUCTS = JobKind(_search, _check, startable=False)
ADD_PRODUCT = JobKind(_add, _check, startable=False)
