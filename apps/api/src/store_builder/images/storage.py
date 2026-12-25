"""Store pictures as records (FR-042).

A place is one spot in a store that shows a picture: the brand, the main picture, the banner, or
one product. It has at most one draft and one picture in use. A kept picture that another one
follows stays, because a published version of the store may still show it.
"""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from store_builder.core.database import Change, Record, StoreData
from store_builder.core.errors import not_found
from store_builder.marketplace.catalog import placeholder_for

IMAGES = "store_images"
# The same shapes as in storefront/src/styles/globals.css, so that nothing is cut off.
SIZES = {
    "brand": (1024, 1024),
    "product": (1024, 1024),
    "hero": (1152, 864),
    "banner": (1536, 656),
}
MOST = 200  # pictures that one store can hold
DROP: Mapping[str, Any] = {"$set": {"status": "discarded", "current": False}, "$unset": {"data": 1}}
HELD: Record = {"status": {"$in": ["draft", "kept"]}}


async def find_image(store: StoreData, image_id: str) -> Record:
    try:
        image = await store.find_one(IMAGES, {"_id": UUID(image_id), **HELD})
    except ValueError:
        image = None
    if image is None:
        raise not_found()
    return image


async def in_a_version(store: StoreData, image: Record) -> bool:
    """Whether a version of the store shows it. Every version must stay complete (NFR-008)."""
    shown = {"settings.home.image.id": str(image["_id"])}
    return await store.find_one("store_configs", shown) is not None


async def find_public_image(store: StoreData, image_id: str) -> Record:
    """A kept picture. A product's picture follows its product."""
    image = await find_image(store, image_id)
    if image["status"] != "kept":
        raise not_found()
    if image["product_id"] and not await store.find_one(
        "products", {"_id": image["product_id"], "status": "approved"}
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
        {"$set": {"image": reference}, "$inc": {"revision": 1}},
        required=True,
    )


async def supplier_photo_withdrawn(store: StoreData, product: Record) -> list[Change]:
    """Stops every use of a supplier's photo, and of pictures made from it (FR-047)."""
    mine: Record = {"product_id": product["_id"], "from_supplier": True}
    used = await store.find_one(IMAGES, {**mine, "current": True})
    changes = [Change(IMAGES, {**mine, **HELD}, DROP)]
    if used:
        changes.append(show_on_product(product, None))
    return changes
