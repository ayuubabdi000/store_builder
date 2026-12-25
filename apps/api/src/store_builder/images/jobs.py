"""Creates or changes one picture in the background (FR-042, FR-043)."""

import asyncio
import logging
import time
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from store_builder.commerce.brand import latest_brand
from store_builder.commerce.products import ACTIVE, active_products
from store_builder.core.database import Change, Insert, Record, StoreData
from store_builder.images.download import MOST_PHOTO, PhotoUnavailable
from store_builder.images.files import BadPicture, check_generated, fit
from store_builder.images.prompts import alt_text, describe, instruct
from store_builder.images.storage import DROP, HELD, IMAGES, MOST, SIZES, place
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.images import LIMITS
from store_builder.models_gateway.stand_in import NAME as STAND_IN

logger = logging.getLogger(__name__)
REFUSALS = {"model_access": "image_access", "model_used_up": "image_used_up"}
ATTEMPTS = 3
# Problems with one picture. After any other one, the next picture would fail too.
ONE_ONLY = {"image_unusable", "image_refused", "image_place_gone"}


async def _no_check(_: StoreData) -> None:
    """The routes check the place that the picture is for."""


async def _run(job: ClaimedJob) -> None:
    async with job.step(job.kind):
        image_id = uuid5(NAMESPACE_URL, f"{job.id}/image")
        await _make(job, image_id, job.input["kind"], job.input["product_id"])


async def missing_places(store: StoreData) -> list[tuple[str, UUID | None]]:
    """Every place that shoppers see and that has neither a picture nor a draft."""
    images = await store.aggregate(IMAGES, [{"$match": HELD}, {"$unset": "data"}])
    taken = {
        (one["kind"], one["product_id"])
        for one in images
        if one["current"] or one["status"] == "draft"
    }
    places: list[tuple[str, UUID | None]] = [("hero", None), ("banner", None)]
    places += [("product", product["_id"]) for product in await active_products(store)]
    return [place for place in places if place not in taken][: max(0, MOST - len(images))]


async def _run_missing(job: ClaimedJob) -> None:
    """One after the other. After a restart, those that were saved are no longer missing."""
    failed = 0
    async with job.step(job.kind):
        for kind, product_id in await missing_places(job.store):
            image_id = uuid5(NAMESPACE_URL, f"{job.id}/{kind}/{product_id}")
            try:
                await _make(job, image_id, kind, product_id)
            except JobFailed as problem:
                if problem.code not in ONE_ONLY:
                    raise
                failed += 1
        if failed:
            raise JobFailed("some_images_missing")


async def _make(job: ClaimedJob, image_id: UUID, kind: str, product_id: UUID | None) -> None:
    """Saves one new picture as a draft."""
    if await job.store.find_one(IMAGES, {"_id": image_id}):
        return  # already saved, just before a restart
    product = None
    if product_id:
        product = await job.store.find_one("products", {"_id": product_id, **ACTIVE})
        if product is None:
            raise JobFailed("image_place_gone")
    source = None
    width, height = SIZES[kind]
    supplier = job.kind == "use_supplier_photo"
    if supplier:
        data = await _supplier_photo(job)
    else:
        if source_id := job.input.get("source_id"):
            source = await job.store.find_one(IMAGES, {"_id": source_id})
            if source is None or "data" not in source:
                raise JobFailed("image_place_gone")
            width, height = source["width"], source["height"]  # it may have an older shape
        data = await _generate(job, kind, product, source, (width, height))
    image: Record = {
        "_id": image_id,
        "job_id": job.id,
        **place(kind, product_id),
        "status": "draft",
        "current": False,
        "alt": alt_text(kind, await latest_brand(job.store), product),
        "width": width,
        "height": height,
        "data": data,
        "source_image_id": source["_id"] if source else None,
        "from_supplier": supplier or bool(source and source["from_supplier"]),
        "is_example": not supplier and _model_name(job) == STAND_IN,
        "created_at": datetime.now(UTC),
    }
    parts: list[Insert | Change] = [
        Change(IMAGES, {**place(kind, product_id), "status": "draft"}, DROP),
        Insert(IMAGES, [image]),
    ]
    if image["from_supplier"]:  # the owner may have taken their permission back just now
        touched = {"$set": {"photo_rights_confirmed_at": await _rights(job)}}
        confirmed = {
            "product_id": product_id,
            "photo_rights_confirmed_at": {"$type": "date"},
        }
        parts.insert(0, Change("product_sources", confirmed, touched, required=True))
    await job.save_together(*parts)


def _model_name(job: ClaimedJob) -> str | None:
    return job.services.images.name if job.services.images else None


async def _generate(
    job: ClaimedJob,
    kind: str,
    product: Record | None,
    source: Record | None,
    size: tuple[int, int],
) -> bytes:
    model = job.services.images
    if model is None:
        raise JobFailed("images_off")
    width, height = size
    request = (job.answer or {}).get("change", "")
    shown = [product] if product else await active_products(job.store)
    prompt = describe(kind, await latest_brand(job.store), shown, request)
    problem = "image_unavailable"
    for attempt in range(1, ATTEMPTS + 1):
        # The same after a restart, and another one for each attempt.
        seed = uuid5(NAMESPACE_URL, f"{job.id}/{attempt}").int % 2**31
        started = time.monotonic()
        try:
            async with job.services.image_turn:
                started = time.monotonic()
                if source:
                    made = await model.edit(
                        str(job.id), source["data"], instruct(request), seed, LIMITS
                    )
                else:
                    made = await model.create(str(job.id), prompt, width, height, seed, LIMITS)
            await job.add_image(model.name, time.monotonic() - started)
            return await asyncio.to_thread(
                check_generated, made, (width, height), LIMITS.most_bytes
            )
        except ModelRefused as refused:
            raise JobFailed(REFUSALS.get(refused.code, "image_refused")) from refused
        except (ModelUnavailable, BadPicture) as bad:
            unusable = isinstance(bad, BadPicture)
            problem = "image_unusable" if unusable else "image_unavailable"
            logger.warning("no picture", extra={**job.log_fields, "reason": str(bad)})
            if attempt < ATTEMPTS and not unusable:
                await asyncio.sleep(job.services.retry_delay(attempt))
    raise JobFailed(problem)


async def _rights(job: ClaimedJob) -> datetime | None:
    source = await job.store.find_one("product_sources", {"product_id": job.input["product_id"]})
    confirmed: datetime | None = source.get("photo_rights_confirmed_at") if source else None
    if confirmed is None:
        raise JobFailed("photo_rights")
    return confirmed


async def _supplier_photo(job: ClaimedJob) -> bytes:
    """Copies the photo, so that a store never links to a marketplace's picture."""
    await _rights(job)
    source = await job.store.find_one("product_sources", {"product_id": job.input["product_id"]})
    address = (source or {}).get("photo_url")
    if not address:
        raise JobFailed("photo_gone")
    try:
        data = await job.services.fetch_photo(address)
        return await asyncio.to_thread(fit, data, SIZES["product"], MOST_PHOTO)
    except (PhotoUnavailable, BadPicture) as problem:
        logger.warning("no photo", extra={**job.log_fields, "reason": str(problem)})
        raise JobFailed("photo_gone") from problem


CREATE_IMAGE = JobKind(_run, _no_check, startable=False)
CREATE_MISSING_IMAGES = JobKind(_run_missing, _no_check, startable=False)
CHANGE_IMAGE = JobKind(_run, _no_check, startable=False)
USE_SUPPLIER_PHOTO = JobKind(_run, _no_check, startable=False)
