"""Looks at the owner's photos, and suggests a name, a text, and a category (012, FR-1116 to 1121).

A suggestion fills only what is empty at that moment. It never has a price. Whatever goes wrong
with one photo, the others go on, and only suggestions that arrived are charged.
"""

import asyncio
import io
import logging
import time
from datetime import UTC, datetime

from PIL import Image

from store_builder.agents.product_photo import INSTRUCTIONS, Suggestion, read_suggestion
from store_builder.commerce.products import active_products
from store_builder.core.database import Change, ConditionFailed, Record, StoreData
from store_builder.images.storage import IMAGES
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.own.drafts import DRAFTS, all_drafts, to_look_at

logger = logging.getLogger(__name__)
ATTEMPTS = 3
IN_A_ROW = 3  # photos without any answer. Then the service is off, and the others are not tried.
WIDEST = 768
REFUSALS = {
    "model_access": "seeing_access",
    "model_used_up": "seeing_used_up",
    "model_refused": "seeing_refused",
}


def _small(data: bytes) -> bytes:
    """Never more than the AI needs, and a kind of file that every service can read."""
    with Image.open(io.BytesIO(data)) as opened:
        photo = opened.convert("RGB")
    photo.thumbnail((WIDEST, WIDEST), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    photo.save(out, "JPEG", quality=85)
    return out.getvalue()


async def _categories(store: StoreData) -> list[str]:
    records = [*await active_products(store), *await all_drafts(store)]
    return list(dict.fromkeys(one["category"] for one in records if one.get("category")))[:12]


async def _run(job: ClaimedJob) -> None:
    if job.services.seeing is None:
        raise JobFailed("seeing_off")
    if not (await job.store.about()).get("photos_to_ai"):
        raise JobFailed("photos_not_shared")
    async with job.step("look_at_photos"):
        silent, problem = 0, ""
        left = job.input["photos"] - job.usage.get("photos", 0)
        for draft in to_look_at(await all_drafts(job.store))[: max(0, left)]:
            try:
                looked, words = await _look(job, draft)
                silent = 0
            except ModelRefused as refused:
                problem = REFUSALS[refused.code]
                if refused.code != "model_refused":  # it would refuse the others as well
                    break
                looked, words = "failed", None
            except ModelUnavailable:
                problem, silent = "seeing_unavailable", silent + 1
                looked, words = "failed", None
            if await _save(job.store, draft["_id"], looked, words):
                await job.add_photo()
            if silent == IN_A_ROW:
                break
        if problem and not job.usage.get("photos"):
            raise JobFailed(problem)


async def _look(job: ClaimedJob, draft: Record) -> tuple[str, Suggestion | None]:
    model = job.services.seeing
    assert model is not None  # noqa: S101
    image = await job.store.find_one(IMAGES, {"_id": draft["photos"][0]})
    if image is None or "data" not in image:
        return "failed", None  # it was removed a moment ago
    photo = await asyncio.to_thread(_small, bytes(image["data"]))
    categories = await _categories(job.store)
    unavailable: ModelUnavailable | None = None
    for attempt in range(1, ATTEMPTS + 1):
        began = time.monotonic()
        try:
            reply = await model.look(INSTRUCTIONS, photo, {"categories": categories})
        except ModelUnavailable as problem:
            unavailable = problem
            logger.warning("no look", extra={**job.log_fields, "reason": str(problem)})
            if attempt < ATTEMPTS:
                await asyncio.sleep(job.services.retry_delay(attempt))
            continue
        tokens = (reply.input_tokens, reply.output_tokens)
        took = time.monotonic() - began
        await job.add_usage(model.name, *tokens, "product", took, attempt > 1)
        try:
            words = read_suggestion(reply.text, categories)
        except ValueError as problem:
            unavailable = None
            logger.warning("unusable look", extra={**job.log_fields, "reason": str(problem)})
            continue
        return ("done", words) if words else ("unclear", None)
    if unavailable:
        raise unavailable
    return "failed", None


async def _save(store: StoreData, draft_id: object, looked: str, words: Suggestion | None) -> bool:
    """Whether something of it was needed. What the owner typed meanwhile always stays."""
    for _ in range(5):
        draft = await store.find_one(DRAFTS, {"_id": draft_id})
        if draft is None:
            return False
        found = words.model_dump(exclude_none=True) if words else {}
        new = {name: value for name, value in found.items() if not draft.get(name)}
        marks = [*draft.get("suggested", []), *new]
        change = {
            "$set": {
                **new,
                **({"suggested": marks} if new else {}),
                "looked": looked,
                "updated_at": datetime.now(UTC),
            },
            "$inc": {"revision": 1},
        }
        same = {"_id": draft_id, "revision": draft["revision"]}
        try:
            await store.save_together(Change(DRAFTS, same, change, required=True))
        except ConditionFailed:
            continue  # the owner typed something at this moment
        return "name" in new
    return False


async def _no_check(_: StoreData) -> None:
    """It has a route of its own, which checks."""


SUGGEST_FROM_PHOTOS = JobKind(_run, _no_check, startable=False)
