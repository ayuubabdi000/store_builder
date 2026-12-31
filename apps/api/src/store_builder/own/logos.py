"""The owner's logo, in its own shape and with its see-through parts (012, FR-1108)."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Request

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.core.database import Change, ConditionFailed, DuplicateRecord, Insert, StoreData
from store_builder.core.errors import AppError
from store_builder.images.files import BadPicture, clean_logo
from store_builder.images.storage import DROP, HELD, IMAGES, check_room, in_a_version, place
from store_builder.own.colors import colors_of, tone_of
from store_builder.own.photos import (
    MOST_BYTES,
    count_upload,
    need_allowed,
    one_at_a_time,
    read_body,
)
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/logo", tags=["own things"])
HERE = {**place("logo", None), "current": True}


class LogoView(Strict):
    id: UUID
    width: int
    height: int
    colors: list[str]  # suggestions for the brand. None for a logo in black or gray.


async def view_logo(store: StoreData) -> LogoView | None:
    found = await store.aggregate(IMAGES, [{"$match": HERE}, {"$unset": "data"}])
    if not found:
        return None
    logo = found[0]
    return LogoView(
        id=logo["_id"], width=logo["width"], height=logo["height"], colors=logo["colors"]
    )


@router.get("")
async def read(workspace: Workspace) -> LogoView | None:
    return await view_logo(workspace.store)


@router.put("")
async def save(
    request: Request, workspace: Workspace, accounts: Accounts, user: CurrentUser
) -> LogoView | None:
    """The body is the picture itself. Shoppers see it with the next version of the store."""
    store = workspace.store
    need_allowed(workspace)
    await check_room(store)
    await count_upload(store, accounts)
    data = await read_body(request)
    try:
        async with one_at_a_time:
            picture, clean = await asyncio.to_thread(clean_logo, data, MOST_BYTES)
            colors, tone = await asyncio.to_thread(lambda: (colors_of(picture), tone_of(picture)))
    except BadPicture as problem:
        raise AppError(
            422, "photo_unusable", str(problem), "Choose another picture for your logo.",
            work_saved=True, fields={"logo": str(problem)},
        ) from None  # fmt: skip
    now = datetime.now(UTC)
    logo = {
        "_id": uuid4(),
        **HERE,
        "status": "kept",
        "alt": "Logo",
        "width": picture.width,
        "height": picture.height,
        "data": clean,
        "source_image_id": None,
        "from_supplier": False,
        "is_example": False,
        "own": True,
        "added_by": user.id,
        "colors": colors,
        "tone": tone,
        "created_at": now,
        "kept_at": now,
    }
    await _replace(store, [Insert(IMAGES, [logo])])
    return await view_logo(store)


@router.delete("")
async def remove(workspace: Workspace) -> None:
    """The name is shown again with the next version of the store."""
    await _replace(workspace.store, [])


async def _replace(store: StoreData, new: list[Insert]) -> None:
    """A logo that a version of the store shows is only put aside, or that version would break."""
    parts: list[Insert | Change] = []
    if old := await store.find_one(IMAGES, HERE):
        shown = await in_a_version(store, old)
        change = {"$set": {"current": False}} if shown else DROP
        parts = [Change(IMAGES, {"_id": old["_id"], **HERE, **HELD}, change, required=True)]
    if not parts and not new:
        return
    try:
        await store.save_together(*parts, *new)
    except (ConditionFailed, DuplicateRecord):
        raise AppError(
            409, "logo_changed", "Your logo was changed a moment ago.",
            "Refresh the page and look at it again.", work_saved=True,
        ) from None  # fmt: skip
