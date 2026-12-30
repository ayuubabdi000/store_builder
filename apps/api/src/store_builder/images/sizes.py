"""Photos in the size that a screen needs (006, FR-505, FR-506).

Each size is made when it is asked for the first time, and then kept. So it also helps pictures and
stores from before.
"""

import asyncio
import io
from datetime import UTC, datetime
from uuid import UUID, uuid4

from PIL import Image

from store_builder.core.database import DuplicateRecord, Record, StoreData
from store_builder.core.errors import not_found
from store_builder.images.storage import IMAGES, SHOWN, find_public_image

WIDTHS = (160, 400, 800, 1200)
QUALITY = 70  # tried with five photos, see research.md of 006
KEPT = "image_sizes"
_making = asyncio.Semaphore(2)  # each needs the processor for a moment


def _shrink(data: bytes, width: int) -> bytes:
    """Never larger than it was. The files are our own, so they are not checked again."""
    picture: Image.Image = Image.open(io.BytesIO(data))
    if picture.width > width:
        height = max(1, round(picture.height * width / picture.width))
        picture = picture.resize((width, height), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    picture.save(out, "WEBP", quality=QUALITY)
    # A photo that is simple already can grow by being saved again.
    return min(out.getvalue(), data, key=len)


async def _about(store: StoreData, image_id: str) -> Record:
    """A kept picture that shoppers may see, without its data."""
    try:
        wanted = {"_id": UUID(image_id), "status": "kept"}
    except ValueError:
        raise not_found() from None
    found = await store.aggregate(IMAGES, [{"$match": wanted}, {"$unset": "data"}])
    if not found:
        raise not_found()
    product = found[0]["product_id"]
    if product and not await store.find_one("products", {"_id": product, **SHOWN}):
        raise not_found()
    return found[0]


async def public_photo(store: StoreData, image_id: str, wish: str | None) -> bytes:
    """`wish` is a width, "full", or nothing for a store that does not know sizes yet."""
    image = await _about(store, image_id)
    if wish == "full":
        return bytes((await find_public_image(store, image_id))["data"])
    if wish is None:
        # A product is shown with at most 800 pixels, and other pictures across the whole page.
        width = 800 if image["product_id"] else 1200
    else:
        width = _width(wish)
    kept = await store.find_one(KEPT, {"image_id": image["_id"], "width": width})
    if kept is None:
        return await _make(store, await find_public_image(store, image_id), width)
    return bytes(kept["data"])


async def own_photo(store: StoreData, image: Record, wish: str) -> bytes:
    """For the owner. The sizes of a draft are not kept, because most drafts are thrown away."""
    width = _width(wish)
    if image["status"] != "kept":
        async with _making:
            return await asyncio.to_thread(_shrink, bytes(image["data"]), width)
    kept = await store.find_one(KEPT, {"image_id": image["_id"], "width": width})
    return bytes(kept["data"]) if kept else await _make(store, image, width)


def _width(wish: str) -> int:
    if wish not in map(str, WIDTHS):
        raise not_found()
    return int(wish)


async def _make(store: StoreData, image: Record, width: int) -> bytes:
    async with _making:
        small = await asyncio.to_thread(_shrink, bytes(image["data"]), width)
    which = {"image_id": image["_id"], "width": width}
    try:
        await store.insert(
            KEPT, {"_id": uuid4(), **which, "data": small, "created_at": datetime.now(UTC)}
        )
    except DuplicateRecord:
        pass  # another first visit was a moment faster, with the same result
    return small
