"""What a store's own website may read: approved products, public fields only (FR-023, FR-024)."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response

from store_builder.agents.schemas import NameValue, ProductOption, Strict
from store_builder.core.config import Settings
from store_builder.core.database import PublicData, Record, StoreData
from store_builder.core.errors import not_found

router = APIRouter(prefix="/stores/{public_id}", tags=["storefront"])
MOST = 100
Availability = Literal["available", "unavailable"]
APPROVED = {"status": "approved"}


class PublicStore(Strict):
    name: str
    currency: str


class PublicImage(Strict):
    kind: Literal["placeholder", "image"]
    ref: str  # a placeholder's name, or a picture's ID
    alt: str


class PublicVariant(Strict):
    id: UUID
    choices: dict[str, str]
    price_minor: int
    availability: Availability


class PublicProduct(Strict):
    """Every field that a shopper may see. Nothing about suppliers belongs here."""

    id: UUID
    slug: str
    name: str
    description: str
    price_minor: int
    currency: str
    category: str
    image: PublicImage
    attributes: list[NameValue]
    options: list[ProductOption]
    variants: list[PublicVariant]
    availability: Availability


async def open_public_store(public_id: str, request: Request) -> StoreData:
    """A store is closed to everyone until its first deployment opens it."""
    settings: Settings = request.app.state.settings
    store = await PublicData(request.app.state.mongo[settings.mongodb_database]).open(public_id)
    if store is None:
        raise not_found()
    return store


def public_product(product: Record) -> PublicProduct:
    same = set(PublicProduct.model_fields) - {"id", "image", "attributes", "options", "variants"}
    image = product["image"]
    return PublicProduct(
        **{name: product[name] for name in same},
        **{name: product.get(name, []) for name in ("attributes", "options", "variants")},
        id=product["_id"],
        image=PublicImage(
            kind="image" if image.get("kind") == "image" else "placeholder",
            ref=str(image.get("ref", "general")),
            alt=image.get("alt") or product["name"],
        ),
    )


async def approved_products(store: StoreData) -> list[Record]:
    order = [("position", 1), ("created_at", 1), ("_id", 1)]
    return await store.find("products", APPROVED, sort=order, limit=MOST)


async def public_products(store: StoreData) -> list[PublicProduct]:
    return [public_product(product) for product in await approved_products(store)]


async def find_product(store: StoreData, slug: str) -> PublicProduct:
    product = await store.find_one("products", {**APPROVED, "slug": slug})
    if product is None:
        raise not_found()
    return public_product(product)


@router.get("")
async def read_store(public_id: str, request: Request, response: Response) -> PublicStore:
    store = await open_public_store(public_id, request)
    brand = await store.find_one("brand_profiles", APPROVED)
    product = await store.find_one("products", APPROVED)
    if brand is None or product is None:
        raise not_found()
    response.headers["Cache-Control"] = "no-store"
    return PublicStore(name=brand["name"], currency=product["currency"])


@router.get("/products")
async def list_products(
    public_id: str, request: Request, response: Response
) -> list[PublicProduct]:
    """In the owner's order. Never stored on the way, so a new price is seen at once."""
    store = await open_public_store(public_id, request)
    response.headers["Cache-Control"] = "no-store"
    return await public_products(store)


@router.get("/products/{slug}")
async def read_product(
    public_id: str, slug: str, request: Request, response: Response
) -> PublicProduct:
    store = await open_public_store(public_id, request)
    response.headers["Cache-Control"] = "no-store"
    return await find_product(store, slug)
