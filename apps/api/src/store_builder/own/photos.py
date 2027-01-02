"""Photos that owners bring in themselves (012, FR-1111, FR-1112, FR-1114).

Each request brings one photo. So a page can show how far it is, one bad photo stops no other, and
after a broken connection only the missing ones are sent again.
"""

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.commerce.products import find_product_of
from store_builder.core.database import (
    AccountData,
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Part,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError
from store_builder.images.files import BadPicture, fit
from store_builder.images.storage import (
    HELD,
    IMAGES,
    MOST,
    SIZES,
    check_room,
    place,
    show_on_product,
)
from store_builder.workspaces.access import OwnedWorkspace, Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["own photos"])
MOST_BYTES = 10 * 1024 * 1024
MOST_A_DAY = MOST + 200  # of one store: all of them in one day, and some tries
FREE = 20  # before somebody has a plan, so that strangers cannot fill the disk
TRIES = 5  # for photos of one product that arrive at the same moment
# A large photo needs much memory while it is open, so only one is, for all stores.
one_at_a_time = asyncio.Semaphore(1)


class Added(Strict):
    id: UUID
    first: bool  # whether shoppers see it before the others


def need_allowed(workspace: OwnedWorkspace) -> None:
    """The owner's word that they may use what is brought in (FR-1115)."""
    if "photos_allowed" in workspace.record["store"]:
        return
    raise AppError(
        409,
        "photos_not_allowed",
        "The owner has not said yet that you may use your own photos here."
        if workspace.helper
        else "Say first that you may use your photos.",
        "Ask the owner of the store to add the first photo."
        if workspace.helper
        else "Confirm it above the button for adding photos.",
        work_saved=True,
    )


def _unusable(problem: str) -> AppError:
    return AppError(
        422, "photo_unusable", problem, "Choose another photo. The others go on.",
        work_saved=True, fields={"photo": problem},
    )  # fmt: skip


async def free_left(store: StoreData) -> int | None:
    """How many more photos somebody without a plan may bring in. None with a plan, and before the
    day on which plans are needed."""
    if store.allowance is None or not store.allowance.needs_plan:
        return None
    mine = [{"$match": {"own": True, **HELD}}, {"$project": {"_id": 1}}]
    return max(0, FREE - len(await store.aggregate(IMAGES, mine)))


async def read_body(request: Request) -> bytes:
    """Stops reading as soon as the photo is too large."""
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MOST_BYTES:
            break
    return bytes(data)


async def count_upload(store: StoreData, accounts: AccountData) -> None:
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    key = hashlib.sha256(f"own photos/{store.store_id}/{today:%Y-%m-%d}".encode()).digest()
    if await accounts.count_attempt(key, today + timedelta(days=1)) > MOST_A_DAY:
        raise AppError(
            409,
            "uploads_used_up",
            f"A store can take in at most {MOST_A_DAY} photos a day.",
            "Go on tomorrow. Everything so far is saved.",
            work_saved=True,
        )


async def known(store: StoreData, photo_id: UUID) -> Record | None:
    """The same photo from an earlier try, of which the answer got lost."""
    return await store.find_one(IMAGES, {"_id": photo_id, "own": True, **HELD})


async def take(
    request: Request, workspace: OwnedWorkspace, accounts: AccountData, photo_id: UUID, user: Any
) -> Record:
    """A clean picture, which is not saved yet. It belongs to no product so far."""
    store = workspace.store
    need_allowed(workspace)
    await check_room(store)
    if await free_left(store) == 0:
        raise AppError(
            409,
            "photos_need_plan",
            f"Without a plan, a store can hold {FREE} of your photos.",
            "Everything so far is saved. With a plan, you can add as many as you like."
            if workspace.helper is None
            else "Ask the owner of this store.",
            work_saved=True,
        )
    await count_upload(store, accounts)
    data = await read_body(request)
    fingerprint = hashlib.sha256(data).digest()
    if await store.find_one(IMAGES, {"fingerprint": fingerprint, "status": "kept"}):
        raise there_already()
    try:
        async with one_at_a_time:
            clean = await asyncio.to_thread(fit, data, SIZES["product"], MOST_BYTES)
    except BadPicture as problem:
        raise _unusable(str(problem)) from None
    width, height = SIZES["product"]
    now = datetime.now(UTC)
    return {
        "_id": photo_id,
        "status": "kept",
        "current": False,
        "width": width,
        "height": height,
        "data": clean,
        "source_image_id": None,
        "from_supplier": False,
        "is_example": False,
        "own": True,
        "added_by": user.id,
        "fingerprint": fingerprint,
        "created_at": now,
        "kept_at": now,
    }


def there_already() -> AppError:
    return AppError(
        409,
        "photo_there_already",
        "This photo is in your store already.",
        "Nothing else is needed.",
        work_saved=True,
    )


@router.post("/products/{product_id}/photos", status_code=201)
async def add_to_product(
    product_id: str,
    id: UUID,
    request: Request,
    workspace: Workspace,
    accounts: Accounts,
    user: CurrentUser,
) -> Added:
    """The body is the photo itself. `id` is chosen by the page, so that it can ask again."""
    store = workspace.store
    if before := await known(store, id):
        return Added(id=id, first=before["current"])
    product = await find_product_of(store, product_id)
    photo = await take(request, workspace, accounts, id, user)
    for _ in range(TRIES):
        product = await find_product_of(store, product_id)
        first = await _goes_first(store, product)
        image = {**photo, **place("product", product["_id"]), "alt": product["name"][:200]}
        try:
            await store.save_together(*_parts(product, image, first))
        except (ConditionFailed, DuplicateRecord):
            if before := await known(store, id):
                return Added(id=id, first=before["current"])
            if await store.find_one(IMAGES, {"fingerprint": photo["fingerprint"], **HELD}):
                raise there_already() from None
            continue  # another photo of this product was a moment faster
        return Added(id=id, first=first)
    raise AppError(
        409, "product_busy", "This product is being changed.", "Send the photo again.",
        work_saved=True,
    )  # fmt: skip


async def _goes_first(store: StoreData, product: Record) -> bool:
    """A real photo comes before a placeholder or a made picture, and after other real ones."""
    here = {**place("product", product["_id"]), "current": True}
    current = await store.find_one(IMAGES, here)
    return current is None or not current.get("own")


def _parts(product: Record, image: Record, first: bool) -> list[Part]:
    here = place("product", product["_id"])
    if first:
        return [
            Change(IMAGES, {**here, "current": True}, {"$set": {"current": False}}),
            Insert(IMAGES, [{**image, "current": True}]),
            show_on_product(product, image),
        ]
    more = {"ref": str(image["_id"]), "alt": image["alt"]}
    return [
        Insert(IMAGES, [image]),
        Change(
            "products",
            {"_id": product["_id"], "revision": product["revision"], "status": product["status"]},
            {
                "$set": {"pictures": [*product.get("pictures", []), more]},
                "$inc": {"revision": 1},
            },
            required=True,
        ),
    ]
