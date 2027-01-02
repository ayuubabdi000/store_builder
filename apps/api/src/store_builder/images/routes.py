"""Creating, changing, keeping, and discarding store pictures (FR-042, FR-043)."""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import Field

from store_builder.agents.schemas import Strict, Text
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.brand import latest_brand
from store_builder.commerce.products import ACTIVE, active_products
from store_builder.commerce.products import MOST as MOST_PRODUCTS
from store_builder.commerce.storefront_routes import open_public_store
from store_builder.core.config import Settings
from store_builder.core.database import (
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.images.jobs import (
    CHANGE_IMAGE,
    CREATE_IMAGE,
    CREATE_MISSING_IMAGES,
    USE_SUPPLIER_PHOTO,
    missing_places,
)
from store_builder.images.sizes import KEPT, own_photo
from store_builder.images.storage import (
    DROP,
    HELD,
    IMAGES,
    MOST,
    SIZES,
    check_room,
    find_image,
    find_public_image,
    in_a_version,
    place,
    show_more,
    show_on_product,
    without,
)
from store_builder.jobs.queue import FAILURES, enqueue
from store_builder.own.photos import free_left
from store_builder.usage.limits import Needs
from store_builder.workspaces.access import Workspace, know_what_is_paid

router = APIRouter(prefix="/workspaces/{workspace_id}/images", tags=["store images"])
public_router = APIRouter(prefix="/stores/{public_id}/images", tags=["storefront"])
Kind = Literal["brand", "hero", "banner", "product"]
LABELS: dict[str, str] = {"brand": "Brand", "hero": "Main picture", "banner": "Banner"}
Wish = Annotated[Text, Field(max_length=500)]


class NewImage(Strict):
    kind: Kind
    product_id: UUID | None = None
    request: Wish = ""


class ImageChange(Strict):
    request: Annotated[Wish, Field(min_length=3)]


class SupplierPhoto(Strict):
    product_id: UUID


class ImageView(Strict):
    id: UUID
    alt: str
    width: int
    height: int
    is_example: bool
    from_supplier: bool
    own: bool  # the owner or a helper brought it in


class PlaceView(Strict):
    kind: Kind
    product_id: UUID | None
    label: str
    width: int
    height: int
    current: ImageView | None
    draft: ImageView | None
    earlier: list[ImageView]  # kept before, newest first. They can be used again.
    more: list[UUID]  # those of them that a product shows too, in the owner's order
    supplier_photo: bool  # one is there, and the owner confirmed that they may use it


class ImagesView(Strict):
    available: bool  # whether pictures can be made at all
    ready: bool  # a brand is needed first
    photos_allowed: bool  # the owner has said that they may use the photos they bring in
    left: int  # how many more pictures the store can hold
    places: list[PlaceView]


async def _view(store: StoreData, settings: Settings) -> ImagesView:
    products = await active_products(store)
    ids = [product["_id"] for product in products]
    images = await store.aggregate(
        IMAGES, [{"$match": HELD}, {"$unset": "data"}, {"$sort": {"kept_at": -1, "_id": 1}}]
    )
    sources = await store.find(
        "product_sources",
        {
            "product_id": {"$in": ids},
            "photo_url": {"$type": "string"},
            "photo_rights_confirmed_at": {"$type": "date"},
        },
        limit=MOST_PRODUCTS * 3,
    )
    usable = {source["product_id"] for source in sources}
    left, free = max(0, MOST - len(images)), await free_left(store)

    def one(kind: Kind, product: Record | None) -> PlaceView:
        product_id = product["_id"] if product else None
        here = [i for i in images if (i["kind"], i["product_id"]) == (kind, product_id)]
        width, height = SIZES[kind]
        return PlaceView(
            kind=kind,
            product_id=product_id,
            label=product["name"] if product else LABELS[kind],
            width=width,
            height=height,
            current=next((_image_view(i) for i in here if i["current"]), None),
            draft=next((_image_view(i) for i in here if i["status"] == "draft"), None),
            earlier=[_image_view(i) for i in here if i["status"] == "kept" and not i["current"]],
            more=[UUID(one["ref"]) for one in (product or {}).get("pictures", [])],
            supplier_photo=product_id in usable,
        )

    return ImagesView(
        available=settings.image_model_provider != "off",
        ready=await latest_brand(store) is not None,
        photos_allowed="photos_allowed" in await store.about(),
        left=left if free is None else min(left, free),
        places=[
            one("brand", None),
            one("hero", None),
            one("banner", None),
            *(one("product", product) for product in products),
        ],
    )


def _image_view(image: Record) -> ImageView:
    same = ("alt", "width", "height", "is_example", "from_supplier")
    own = image.get("own", False)
    return ImageView(id=image["_id"], own=own, **{key: image[key] for key in same})


def _settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def _refuse(code: str) -> AppError:
    message, next_action = FAILURES[code]
    return AppError(409, code, message, next_action, work_saved=True)


async def _picture(store: StoreData, image_id: str) -> Record:
    """One of the pictures on this page. A logo has a page of its own."""
    image = await find_image(store, image_id)
    if image["kind"] not in SIZES:
        raise not_found()
    return image


async def _product(store: StoreData, product_id: UUID | None) -> Record:
    product = await store.find_one("products", {"_id": product_id, **ACTIVE})
    if product is None:
        raise not_found()
    return product


async def _start(
    store: StoreData,
    settings: Settings,
    user: Any,
    job: str,
    request: str,
    details: Record,
    pictures: int = 0,
) -> None:
    kinds = {
        "create_image": CREATE_IMAGE,
        "create_missing_images": CREATE_MISSING_IMAGES,
        "change_image": CHANGE_IMAGE,
        "use_supplier_photo": USE_SUPPLIER_PHOTO,
    }
    if job != "use_supplier_photo" and settings.image_model_provider == "off":
        raise _refuse("images_off")
    await check_room(store)
    needs = Needs(pictures=pictures) if pictures else None
    await enqueue(store, job, kinds[job].version, user.id, request or None, details, needs=needs)


@router.get("")
async def read(workspace: Workspace, request: Request, user: CurrentUser) -> ImagesView:
    await know_what_is_paid(workspace, request, user)
    return await _view(workspace.store, _settings(request))


@router.post("", status_code=202)
async def create(body: NewImage, workspace: Workspace, user: CurrentUser, request: Request) -> None:
    store = workspace.store
    if (body.kind == "product") != (body.product_id is not None):
        raise AppError(
            422,
            "image_place_unclear",
            "It is not clear what this picture is for.",
            "Choose a product, or one of the store's own pictures.",
        )
    workspace.need_products_only(body.kind)
    if body.product_id:
        await _product(store, body.product_id)
    elif await latest_brand(store) is None:
        raise _refuse("brand_missing")
    details = place(body.kind, body.product_id)
    await _start(store, _settings(request), user, "create_image", body.request, details)


@router.post("/missing", status_code=202)
async def create_missing(workspace: Workspace, user: CurrentUser, request: Request) -> None:
    """Makes a draft for every place of the store that still shows a placeholder."""
    store = workspace.store
    if await latest_brand(store) is None:
        raise _refuse("brand_missing")
    await check_room(store)
    missing = await missing_places(store)
    if not missing:
        raise AppError(
            409,
            "no_images_missing",
            "Every place has a picture or a draft already.",
            "Open a picture to change it.",
            work_saved=True,
        )
    await _start(store, _settings(request), user, "create_missing_images", "", {}, len(missing))


@router.post("/supplier-photo", status_code=202)
async def use_supplier_photo(
    body: SupplierPhoto, workspace: Workspace, user: CurrentUser, request: Request
) -> None:
    """Copies the photo as a draft, once the owner has confirmed that they may use it."""
    store = workspace.store
    product = await _product(store, body.product_id)
    source = await store.find_one(
        "product_sources", {"product_id": product["_id"], "photo_url": {"$type": "string"}}
    )
    if source is None:
        raise not_found()
    if not source.get("photo_rights_confirmed_at"):
        raise _refuse("photo_rights")
    details = place("product", product["_id"])
    await _start(store, _settings(request), user, "use_supplier_photo", "", details)


@router.post("/{image_id}/change", status_code=202)
async def change(
    image_id: str, body: ImageChange, workspace: Workspace, user: CurrentUser, request: Request
) -> None:
    """Makes a changed copy as a new draft. The picture in use stays as it is."""
    image = await _picture(workspace.store, image_id)
    workspace.need_products_only(image["kind"])
    details = {**place(image["kind"], image["product_id"]), "source_id": image["_id"]}
    await _start(workspace.store, _settings(request), user, "change_image", body.request, details)


@router.post("/{image_id}/keep")
async def keep(
    image_id: str, workspace: Workspace, user: CurrentUser, request: Request
) -> ImagesView:
    """Uses a draft, or an earlier picture, in its place. This is the owner's approval."""
    store = workspace.store
    image = await _picture(store, image_id)
    workspace.need_products_only(image["kind"])
    if image["current"]:
        return await _view(store, _settings(request))  # an earlier click
    here = place(image["kind"], image["product_id"])
    parts: list[Insert | Change] = [
        Change(IMAGES, {**here, "current": True}, {"$set": {"current": False}}),
        Change(
            IMAGES,
            {"_id": image["_id"], **HELD},
            {"$set": {"status": "kept", "current": True, "kept_at": datetime.now(UTC)}},
            required=True,
        ),
        Insert(
            "events",
            [
                new_event(
                    "approval.recorded",
                    user_id=user.id,
                    subject_type="image",
                    subject_id=image["_id"],
                )
            ],
        ),
    ]
    if image["product_id"]:
        parts.append(show_on_product(await _product(store, image["product_id"]), image))
    await _save(store, parts)
    return await _view(store, _settings(request))


class MorePictures(Strict):
    pictures: list[UUID] = Field(max_length=MOST)


@router.put("/more/{product_id}")
async def more(
    product_id: UUID, body: MorePictures, workspace: Workspace, request: Request
) -> ImagesView:
    """The other pictures of a product, in this order. Shoppers see them at once (FR-438)."""
    store = workspace.store
    product = await _product(store, product_id)
    mine = {"_id": {"$in": body.pictures}, "product_id": product_id, "status": "kept"}
    found = {
        one["_id"]: one
        for one in await store.aggregate(
            IMAGES, [{"$match": {**mine, "current": False}}, {"$unset": "data"}]
        )
    }
    if set(found) != set(body.pictures) or len(found) != len(body.pictures):
        raise _changed()
    await _save(store, [show_more(product, [found[one] for one in body.pictures])])
    return await _view(store, _settings(request))


@router.post("/{image_id}/discard")
async def discard(image_id: str, workspace: Workspace, request: Request) -> ImagesView:
    """Deletes a picture. If it was in use, its place shows a placeholder again.

    One that a version of the store shows is only put aside, or that version would be broken.
    """
    store = workspace.store
    image = await _picture(store, image_id)
    workspace.need_products_only(image["kind"])
    seen = {"_id": image["_id"], "current": image["current"], **HELD}
    change = DROP
    if await in_a_version(store, image):
        if not image["current"]:
            raise AppError(
                409,
                "image_in_version",
                "A version of your store shows this picture, so it is kept.",
                "Nothing else is needed. New versions do not use it.",
                work_saved=True,
            )
        change = {"$set": {"current": False}}
    parts: list[Insert | Change] = [Change(IMAGES, seen, change, required=True)]
    if image["current"] and image["product_id"]:
        product = await store.find_one("products", {"_id": image["product_id"], **ACTIVE})
        if product:
            parts.append(show_on_product(product, None))
    elif image["product_id"]:
        product = await store.find_one("products", {"_id": image["product_id"], **ACTIVE})
        if product and (left := without(product, image)):
            same = {"_id": product["_id"], "revision": product["revision"]}
            update = {"$set": left, "$inc": {"revision": 1}}
            parts.append(Change("products", same, update, required=True))
    await _save(store, parts)
    if change is DROP:
        await store.delete(KEPT, {"image_id": image["_id"]})
    return await _view(store, _settings(request))


def _changed() -> AppError:
    return AppError(
        409,
        "image_changed",
        "This picture changed since you opened it.",
        "Refresh the page and check it again.",
        work_saved=True,
    )


async def _save(store: StoreData, parts: list[Insert | Change]) -> None:
    try:
        await store.save_together(*parts)
    except (ConditionFailed, DuplicateRecord):
        raise _changed() from None


def _file(image: Record, cache: str) -> Response:
    headers = {"Cache-Control": cache, "X-Content-Type-Options": "nosniff"}
    return Response(image["data"], media_type="image/webp", headers=headers)


@router.get("/{image_id}/file")
async def private_file(image_id: str, workspace: Workspace, w: str | None = None) -> Response:
    """Drafts too, but for the owner only. `w` is a width, for a small place on the page."""
    image = await find_image(workspace.store, image_id)
    if w is not None:
        image = {**image, "data": await own_photo(workspace.store, image, w)}
    return _file(image, "no-store")


@public_router.get("/{image_id}")
async def public_file(public_id: str, image_id: str, request: Request) -> Response:
    """Kept pictures of an open store."""
    image = await find_public_image(await open_public_store(public_id, request), image_id)
    return _file(image, "public, max-age=300")
