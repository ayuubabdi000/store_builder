"""Arranges a shop by fixed rules, for owners who sell already (012, FR-1126).

It asks no AI and needs no business plan. The result has the same shape and passes the same checks
as what the Store Builder agent makes. All words are the owner's own, or plain names of the parts.
"""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from store_builder.agents.schemas import TEST_NOTICE
from store_builder.agents.store_builder_agent import possible_sections, useful_filters
from store_builder.commerce.products import slug_of
from store_builder.commerce.store_config import (
    CatalogSettings,
    Collection,
    Commerce,
    MenuItem,
    Pages,
    Picture,
    Section,
    StoreConfig,
    brand_settings,
)
from store_builder.core.database import Record

MOST_COLLECTIONS = 12
MOST_IN_MENU = 4  # besides the links that every store has
MOST_FEATURED = 8
MOST_FILTERS = 6
WORDS = {
    "en": {
        "featured": "Our products",
        "collections": "Shop by category",
        "about": "About us",
        "more": "More",
    },
    "so": {
        "featured": "Alaabtayada",
        "collections": "Ku raadi nooca",
        "about": "Nagu saabsan",
        "more": "Kuwa kale",
    },
}


def _collections(products: Sequence[Record], more: str) -> list[Collection]:
    """One for each category. Two spellings of the same one, like "bags" and "Bags", are one."""
    groups: dict[str, list[Record]] = {}
    for product in products:
        groups.setdefault(product["category"].casefold(), []).append(product)
    kept = list(groups.values())
    rest: list[Record] = []
    if len(kept) > MOST_COLLECTIONS:
        rest = [one for group in kept[MOST_COLLECTIONS - 1 :] for one in group]
        kept = kept[: MOST_COLLECTIONS - 1]
    found = []
    for number, group in enumerate(kept, start=1):
        names = {one["category"] for one in group}
        # A whole category also takes in products that are added later.
        members: dict[str, Any] = (
            {"category": group[0]["category"]}
            if len(names) == 1
            else {"product_ids": [one["_id"] for one in group]}
        )
        name = group[0]["category"]
        slug = f"{slug_of(name)[:90].strip('-')}-{number}"
        found.append(Collection(slug=slug, name=name, **members))
    if rest:
        ids = [one["_id"] for one in rest]
        found.append(Collection(slug=f"more-{MOST_COLLECTIONS}", name=more, product_ids=ids))
    return found


def _featured(products: Sequence[Record]) -> list[UUID]:
    """One from each category first, so that the first page shows the whole range. Within a
    category, the owner's own order counts."""
    seen: set[str] = set()
    first: list[UUID] = []
    others: list[UUID] = []
    for product in products:
        kind = product["category"].casefold()
        (others if kind in seen else first).append(product["_id"])
        seen.add(kind)
    return (first + others)[:MOST_FEATURED]


def arrange_by_rules(
    brand: Record,
    products: Sequence[Record],
    images: Sequence[Record],
    language: str = "en",
) -> StoreConfig:
    words = WORDS[language if language in WORDS else "en"]
    collections = _collections(products, words["more"])
    several = len(collections) > 1
    allowed = possible_sections(products, images)
    pictures = {image["kind"]: Picture(id=image["_id"], alt=image["alt"]) for image in images}
    home = [
        Section(
            type="hero",
            heading=brand["name"],
            text=brand["tagline"],
            image=pictures.get("hero"),
        ),
        Section(type="featured", heading=words["featured"], product_ids=_featured(products)),
    ]
    if several:
        home.append(Section(type="collections", heading=words["collections"]))
    if "banner" in allowed:
        home.append(Section(type="banner", heading=brand["name"], image=pictures["banner"]))
    links = collections[:MOST_IN_MENU] if several else []
    return StoreConfig(
        brand=brand_settings(brand),
        navigation=[
            MenuItem(label="Shop all", page="products"),
            *(MenuItem(label=c.name[:30], page="collection", collection=c.slug) for c in links),
            MenuItem(label="About", page="about"),
        ],
        collections=collections,
        home=home,
        catalog=CatalogSettings(filters=list(useful_filters(products).values())[:MOST_FILTERS]),
        pages=Pages(
            about_heading=words["about"],
            about_text=brand["description"][:1000],
            notices=[TEST_NOTICE],
        ),
        commerce=Commerce(currency=products[0]["currency"]),
        footer=brand["tagline"],
    )
