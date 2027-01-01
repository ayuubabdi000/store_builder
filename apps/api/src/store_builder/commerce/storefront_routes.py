"""What a store's own website may read: approved products, public fields only (FR-023, FR-024)."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response

from store_builder.agents.schemas import NameValue, ProductOption, Strict
from store_builder.commerce.lowering import asked
from store_builder.commerce.product_reviews import PublicReview, Stars, reviews_of, stars_of
from store_builder.commerce.selling import is_real, ways
from store_builder.commerce.stock import NOTHING_COUNTED, Pieces, enough, pieces_of
from store_builder.core.config import Settings
from store_builder.core.database import PublicData, Record, StoreData
from store_builder.core.errors import not_found

router = APIRouter(prefix="/stores/{public_id}", tags=["storefront"])
MOST = 100
IN_A_LIST = 4  # further pictures of each product. Its own page has all of them.
Availability = Literal["available", "unavailable"]
APPROVED = {"status": "approved"}
# What shoppers may see. A product that is against the rules is kept back (006, FR-504).
SOLD: Record = {**APPROVED, "held": {"$exists": False}}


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
    usual_minor: int | None = None
    availability: Availability


class PublicProduct(Strict):
    """Every field that a shopper may see. Nothing about suppliers belongs here."""

    id: UUID
    slug: str
    name: str
    description: str
    price_minor: int  # what it costs now
    usual_minor: int | None = None  # the higher price before it was lowered
    currency: str
    category: str
    image: PublicImage
    pictures: list[PublicImage]  # more of them, after the first one
    attributes: list[NameValue]
    options: list[ProductOption]
    variants: list[PublicVariant]
    availability: Availability
    stars: Stars | None = None  # as soon as somebody has written a review


class PublicSelling(Strict):
    """What shoppers should know before they buy (FR-439). No number that receives money."""

    delivery_from_minor: int | None  # of the cheapest area
    delivery_to_minor: int | None  # of the dearest one
    areas: int
    collect: bool
    ways_to_pay: list[str]  # such as "EVC Plus", or "cash"
    return_days: int
    currency: str


async def public_selling(store: StoreData) -> PublicSelling | None:
    """Nothing, unless the store takes real orders."""
    if not is_real(await store.about()):
        return None
    selling = await ways(store)
    product = await store.find_one("products", APPROVED)
    prices = [area["price_minor"] for area in selling["areas"]]
    return PublicSelling(
        delivery_from_minor=min(prices, default=None),
        delivery_to_minor=max(prices, default=None),
        areas=len(prices),
        collect=selling["collect"]["on"],
        ways_to_pay=[one.get("service", "cash") for one in selling["methods"] if one["on"]],
        return_days=selling["return_days"],
        currency=product["currency"] if product else "USD",
    )


async def open_public_store(public_id: str, request: Request) -> StoreData:
    """A store is closed to everyone until its first deployment opens it."""
    settings: Settings = request.app.state.settings
    store = await PublicData(request.app.state.mongo[settings.mongodb_database]).open(public_id)
    if store is None:
        raise not_found()
    return store


def public_product(
    product: Record, pieces: Pieces = NOTHING_COUNTED, stars: Stars | None = None
) -> PublicProduct:
    """What is sold out is not available. How many pieces there are is never in the answer."""
    apart = {
        "price_minor",
        "usual_minor",
        "id",
        "image",
        "pictures",
        "attributes",
        "options",
        "variants",
        "availability",
        "stars",
    }
    same = set(PublicProduct.model_fields) - apart
    prices = asked(product)

    def offered(own: str, variant_id: UUID | None) -> Availability:
        there = own == "available" and enough(pieces, product["_id"], variant_id)
        return "available" if there else "unavailable"

    variants = [
        {
            **one,
            "price_minor": prices[one["id"]].now,
            "usual_minor": prices[one["id"]].usual,
            "availability": offered(one["availability"], one["id"]),
        }
        for one in product.get("variants", [])
    ]
    # With versions, the store looks at each of them.
    own: Availability = product["availability"]
    image = product["image"]
    return PublicProduct(
        **{name: product[name] for name in same},
        **{name: product.get(name, []) for name in ("attributes", "options")},
        variants=[PublicVariant(**one) for one in variants],
        availability=own if variants else offered(own, None),
        id=product["_id"],
        stars=stars,
        price_minor=prices[None].now,
        usual_minor=prices[None].usual,
        image=PublicImage(
            kind="image" if image.get("kind") == "image" else "placeholder",
            ref=str(image.get("ref", "general")),
            alt=image.get("alt") or product["name"],
        ),
        pictures=[PublicImage(kind="image", **one) for one in product.get("pictures", [])],
    )


async def approved_products(store: StoreData) -> list[Record]:
    order = [("position", 1), ("created_at", 1), ("_id", 1)]
    return await store.find("products", SOLD, sort=order, limit=MOST)


async def public_products(store: StoreData) -> list[PublicProduct]:
    pieces = await pieces_of(store)
    stars = await stars_of(store)
    return [
        public_product(
            {**product, "pictures": product.get("pictures", [])[:IN_A_LIST]},
            pieces,
            stars.get(product["_id"]),
        )
        for product in await approved_products(store)
    ]


async def find_product(store: StoreData, slug: str) -> PublicProduct:
    product = await store.find_one("products", {**SOLD, "slug": slug})
    if product is None:
        raise not_found()
    pieces, stars = await pieces_of(store, [product["_id"]]), await stars_of(store)
    return public_product(product, pieces, stars.get(product["_id"]))


async def reviews_at(store: StoreData, slug: str) -> tuple[Record, list[PublicReview]]:
    product = await store.find_one("products", {**SOLD, "slug": slug})
    if product is None:
        raise not_found()
    return product, await reviews_of(store, product["_id"])


@router.get("")
async def read_store(public_id: str, request: Request, response: Response) -> PublicStore:
    store = await open_public_store(public_id, request)
    brand = await store.find_one("brand_profiles", APPROVED)
    product = await store.find_one("products", APPROVED)
    if brand is None or product is None:
        raise not_found()
    response.headers["Cache-Control"] = "no-store"
    return PublicStore(name=brand["name"], currency=product["currency"])


@router.get("/selling")
async def read_selling(public_id: str, request: Request, response: Response) -> PublicSelling:
    store = await open_public_store(public_id, request)
    response.headers["Cache-Control"] = "no-store"
    if (found := await public_selling(store)) is None:
        raise not_found()
    return found


@router.get("/products")
async def list_products(
    public_id: str, request: Request, response: Response
) -> list[PublicProduct]:
    """In the owner's order. Never stored on the way, so a new price is seen at once."""
    store = await open_public_store(public_id, request)
    response.headers["Cache-Control"] = "no-store"
    return await public_products(store)


@router.get("/reviews/{slug}")
async def read_reviews(
    public_id: str, slug: str, request: Request, response: Response
) -> list[PublicReview]:
    """All of them, the newest first."""
    store = await open_public_store(public_id, request)
    response.headers["Cache-Control"] = "no-store"
    return (await reviews_at(store, slug))[1]


@router.get("/products/{slug}")
async def read_product(
    public_id: str, slug: str, request: Request, response: Response
) -> PublicProduct:
    store = await open_public_store(public_id, request)
    response.headers["Cache-Control"] = "no-store"
    return await find_product(store, slug)
