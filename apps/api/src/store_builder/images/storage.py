"""Store pictures as records (FR-042).

A place is one spot in a store that shows a picture: the brand, the main picture, the banner, or
one product. It has at most one draft and one picture in use. A kept picture that another one
follows stays, because a published version of the store may still show it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any
from uuid import UUID

from store_builder.core.database import Change, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.marketplace.catalog import placeholder_for

IMAGES = "store_images"
# The same shapes as in storefront/src/styles/globals.css, so that nothing is cut off.
SIZES = {
    "brand": (1024, 1024),
    "product": (1024, 1024),
    "hero": (1152, 864),
    "banner": (1536, 656),
}
# Pictures that one store can hold, for all its products together. One takes about 0.1 MB with its
# small sizes, so a full store about 0.1 GB, and as much in each backup.
MOST = 1_000
DROP: Mapping[str, Any] = {"$set": {"status": "discarded", "current": False}, "$unset": {"data": 1}}
# The same as SOLD in commerce/storefront_routes.py, which needs this file.
SHOWN: Record = {"status": "approved", "held": {"$exists": False}}
HELD: Record = {"status": {"$in": ["draft", "kept"]}}


async def find_image(store: StoreData, image_id: str) -> Record:
    try:
        image = await store.find_one(IMAGES, {"_id": UUID(image_id), **HELD})
    except ValueError:
        image = None
    if image is None:
        raise not_found()
    return image


async def check_room(store: StoreData) -> None:
    if len(await store.aggregate(IMAGES, [{"$match": HELD}, {"$project": {"_id": 1}}])) >= MOST:
        raise AppError(
            409,
            "too_many_images",
            f"A store can hold at most {MOST} pictures.",
            "Discard a picture that you do not use.",
            work_saved=True,
        )


async def in_a_version(store: StoreData, image: Record) -> bool:
    """Whether a version of the store shows it. Every version must stay complete (NFR-008)."""
    number = str(image["_id"])
    shown = {"$or": [{"settings.home.image.id": number}, {"settings.logo.id": number}]}
    return await store.find_one("store_configs", shown) is not None


async def find_public_image(store: StoreData, image_id: str) -> Record:
    """A kept picture. A product's picture follows its product."""
    image = await find_image(store, image_id)
    if image["status"] != "kept":
        raise not_found()
    if image["product_id"] and not await store.find_one(
        "products", {"_id": image["product_id"], **SHOWN}
    ):
        raise not_found()
    return image


def place(kind: str, product_id: UUID | None) -> Record:
    return {"kind": kind, "product_id": product_id}


def placeholder(product: Record) -> Record:
    return {
        "kind": "placeholder",
        "ref": placeholder_for(product["category"], product["name"]),
        "alt": product["name"],
    }


def without(product: Record, *images: Record | None) -> Record:
    """The product's other pictures, if some of these were among them."""
    gone = {str(image["_id"]) for image in images if image}
    more = product.get("pictures", [])
    left = [one for one in more if one["ref"] not in gone]
    return {"pictures": left} if len(left) != len(more) else {}


def show_more(product: Record, images: Sequence[Record]) -> Change:
    """The other pictures of a product, in the owner's order."""
    pictures = [{"ref": str(one["_id"]), "alt": one["alt"][:200]} for one in images]
    return Change(
        "products",
        {"_id": product["_id"], "revision": product["revision"], "status": {"$ne": "archived"}},
        {"$set": {"pictures": pictures}, "$inc": {"revision": 1}},
        required=True,
    )


def show_on_product(product: Record, image: Record | None) -> Change:
    """Makes the product refer to this picture, or to a placeholder."""
    reference = (
        {"kind": "image", "ref": str(image["_id"]), "alt": product["name"]}
        if image
        else placeholder(product)
    )
    return Change(
        "products",
        {"_id": product["_id"], "revision": product["revision"], "status": {"$ne": "archived"}},
        {"$set": {"image": reference, **without(product, image)}, "$inc": {"revision": 1}},
        required=True,
    )


async def supplier_photo_withdrawn(store: StoreData, product: Record) -> list[Change]:
    """Stops every use of a supplier's photo, and of pictures made from it (FR-047)."""
    mine: Record = {"product_id": product["_id"], "from_supplier": True}
    used = await store.find_one(IMAGES, {**mine, "current": True})
    changes = [Change(IMAGES, {**mine, **HELD}, DROP)]
    gone = await store.find(IMAGES, {**mine, **HELD}, limit=MOST)
    left = without(product, *gone)
    if used:
        shown = show_on_product(product, None)
        changes.append(replace(shown, update=_with(shown.update, left)))
    elif left:
        same = {"_id": product["_id"], "revision": product["revision"]}
        changes.append(
            Change("products", same, {"$set": left, "$inc": {"revision": 1}}, required=True)
        )
    return changes


def _with(update: Mapping[str, Any], fields: Record) -> Record:
    return {**update, "$set": {**update["$set"], **fields}}
