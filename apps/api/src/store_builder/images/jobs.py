"""Creates or changes one picture in the background (FR-042, FR-043)."""

import asyncio
import logging
import time
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

from store_builder.commerce.brand import latest_brand
from store_builder.commerce.products import ACTIVE, active_products
from store_builder.core.database import Change, Insert, Record, StoreData
from store_builder.images.download import MOST_PHOTO, PhotoUnavailable
from store_builder.images.files import BadPicture, check_generated, fit
from store_builder.images.prompts import alt_text, describe, instruct
from store_builder.images.storage import DROP, IMAGES, SIZES, place
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.images import LIMITS
from store_builder.models_gateway.stand_in import NAME as STAND_IN

logger = logging.getLogger(__name__)
REFUSALS = {"model_access": "image_access", "model_used_up": "image_used_up"}
ATTEMPTS = 3


async def _no_check(_: StoreData) -> None:
    """The routes check the place that the picture is for."""


async def _run(job: ClaimedJob) -> None:
    async with job.step(job.kind):
        image_id = uuid5(NAMESPACE_URL, f"{job.id}/image")
        if await job.store.find_one(IMAGES, {"_id": image_id}):
            return  # already saved, just before a restart
        kind, product_id = job.input["kind"], job.input["product_id"]
        product = None
        if product_id:
            product = await job.store.find_one("products", {"_id": product_id, **ACTIVE})
            if product is None:
                raise JobFailed("image_place_gone")
        source = None
        if job.kind == "use_supplier_photo":
            data = await _supplier_photo(job)
        else:
            if source_id := job.input.get("source_id"):
                source = await job.store.find_one(IMAGES, {"_id": source_id})
                if source is None or "data" not in source:
                    raise JobFailed("image_place_gone")
            data = await _generate(job, kind, product, source)
        width, height = SIZES[kind]
        supplier = job.kind == "use_supplier_photo"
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
    job: ClaimedJob, kind: str, product: Record | None, source: Record | None
) -> bytes:
    model = job.services.images
    if model is None:
        raise JobFailed("images_off")
    width, height = SIZES[kind]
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
CHANGE_IMAGE = JobKind(_run, _no_check, startable=False)
USE_SUPPLIER_PHOTO = JobKind(_run, _no_check, startable=False)
