"""How one store is arranged. This is data that the shared storefront reads, never code (FR-020).

storefront/config.schema.json is made from these models:
uv run python -m store_builder.commerce.store_config
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import Field

from store_builder.agents.brand import look_problems
from store_builder.agents.schemas import Colors, Line, Name, Phrase, Strict, Text
from store_builder.commerce.products import slug_of
from store_builder.core.database import Record

SCHEMA_VERSION = 1
SCHEMA_FILE = Path(__file__).resolve().parents[5] / "storefront" / "config.schema.json"
TEST_NOTICE = "This is a test store. Orders are not real."
Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=100)]
Heading = Annotated[Line, Field(min_length=1, max_length=80)]
Body = Annotated[Text, Field(max_length=1000)]
Sort = Literal["featured", "newest", "price_low", "price_high", "name"]


class Brand(Strict):
    name: Annotated[Line, Field(min_length=1, max_length=80)]
    tagline: Annotated[Line, Field(min_length=1, max_length=160)]
    description: Annotated[Text, Field(min_length=1, max_length=1000)]
    colors: Colors
    font: Name


class MenuItem(Strict):
    label: Annotated[Line, Field(min_length=1, max_length=30)]
    page: Literal["home", "products", "collection", "about"]
    collection: Slug | None = None  # only for a collection


class Collection(Strict):
    """Holds a whole category, or chosen products."""

    slug: Slug
    name: Name
    intro: Annotated[Text, Field(max_length=300)] = ""
    category: Name | None = None
    product_ids: list[UUID] = Field(default_factory=list, max_length=100)


class Picture(Strict):
    id: UUID
    alt: Phrase


class Section(Strict):
    type: Literal["hero", "featured", "collections", "banner", "about"]
    heading: Heading
    text: Annotated[Text, Field(max_length=300)] = ""
    product_ids: list[UUID] = Field(default_factory=list, max_length=8)  # only for "featured"
    image: Picture | None = None  # only for "hero" and "banner"


class Filter(Strict):
    kind: Literal["category", "price", "option", "attribute"]
    name: Name | None = None  # which option or attribute


class CatalogSettings(Strict):
    default_sort: Sort = "featured"
    filters: list[Filter] = Field(default_factory=list, max_length=6)


class Pages(Strict):
    about_heading: Heading
    about_text: Body
    notices: list[Phrase] = Field(min_length=1, max_length=4)


class Commerce(Strict):
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    delivery_area: Annotated[Line, Field(max_length=200)] = ""
    checkout: Literal["test_orders"] = "test_orders"  # there is no way to pay


class Settings(Strict):
    schema_version: Literal[1] = 1
    brand: Brand
    navigation: list[MenuItem] = Field(min_length=1, max_length=7)
    collections: list[Collection] = Field(min_length=1, max_length=12)
    home: list[Section] = Field(min_length=1, max_length=5)
    catalog: CatalogSettings
    pages: Pages
    commerce: Commerce
    footer: Annotated[Text, Field(max_length=300)] = ""


def _members(collection: Collection, products: Sequence[Record]) -> set[UUID]:
    chosen = set(collection.product_ids)
    return {
        p["_id"] for p in products if p["_id"] in chosen or p["category"] == collection.category
    }


def config_problems(settings: Settings, products: Sequence[Record]) -> list[str]:
    """What the schema cannot see. `products` are the approved ones of this store."""
    known = {product["_id"] for product in products}
    categories = {product["category"] for product in products}
    slugs = [collection.slug for collection in settings.collections]
    problems = []
    if len(set(slugs)) != len(slugs):
        problems.append("collections: give each one a different address.")
    reached: set[UUID] = set()
    for collection in settings.collections:
        reached |= _members(collection, products)
        if collection.category and collection.category not in categories:
            problems.append(f"collections.{collection.slug}: there is no such category.")
        if not set(collection.product_ids) <= known:
            problems.append(f"collections.{collection.slug}: it has an unknown product.")
        if not _members(collection, products):
            problems.append(f"collections.{collection.slug}: it is empty.")
    lost = [product["name"] for product in products if product["_id"] not in reached]
    if lost:
        problems.append(f"collections: these products are in none: {', '.join(lost[:5])}.")
    for item in settings.navigation:
        if (item.page == "collection") != (item.collection is not None):
            problems.append(f'navigation: "{item.label}" must name a collection only if it is one.')
        elif item.collection and item.collection not in slugs:
            problems.append(f'navigation: "{item.label}" goes to an unknown collection.')
    if all(item.page != "products" for item in settings.navigation):
        problems.append("navigation: add a link to all products.")
    types = [section.type for section in settings.home]
    if len(set(types)) != len(types):
        problems.append("home: use each section once.")
    for section in settings.home:
        if not set(section.product_ids) <= known:
            problems.append(f"home.{section.type}: it has an unknown product.")
        if section.type == "featured" and not section.product_ids:
            problems.append("home.featured: choose at least one product.")
    choices = {
        "option": {option["name"] for p in products for option in p.get("options", [])},
        "attribute": {fact["name"] for p in products for fact in p.get("attributes", [])},
    }
    for one in settings.catalog.filters:
        if (one.kind in choices) != (one.name is not None):
            problems.append(f"catalog.filters: {one.kind} has a wrong name.")
        elif one.name and one.name not in choices[one.kind]:
            problems.append(f'catalog.filters: no product has "{one.name}".')
    if any(product["currency"] != settings.commerce.currency for product in products):
        problems.append("commerce.currency: it must be the currency of the products.")
    if TEST_NOTICE not in settings.pages.notices:
        problems.append("pages.notices: shoppers must see that this is a test store.")
    look = look_problems(settings.brand.colors.model_dump(), settings.brand.font)
    return problems + [f"brand.{name}: {text}" for name, text in look.items()]


def brand_settings(brand: Record) -> Brand:
    """Copied from the approved brand by code, so that no agent retypes it."""
    return Brand.model_validate(
        {key: brand[key] for key in ("name", "tagline", "description", "colors", "font")}
    )


def standard_settings(
    brand: Record, products: Sequence[Record], images: Sequence[Record], delivery_area: str = ""
) -> Settings:
    """A complete store without any AI. It is what remains when an agent's proposal is unusable."""
    categories = list(dict.fromkeys(product["category"] for product in products))[:12]
    collections, used = [], set()
    for number, category in enumerate(categories, start=1):
        slug = slug_of(category)
        slug = f"{slug}-{number}" if slug in used else slug
        used.add(slug)
        collections.append(Collection(slug=slug, name=category, category=category))
    if extra := [p["_id"] for p in products if p["category"] not in categories]:
        collections[-1].product_ids = extra
    pictures = {
        i["kind"]: Picture(id=i["_id"], alt=i["alt"]) for i in images if i.get("current", True)
    }
    # One from each category first, so that the home page shows the whole range.
    first = {product["category"]: product["_id"] for product in reversed(products)}
    featured = [p["_id"] for p in products if p["_id"] in first.values()]
    featured += [p["_id"] for p in products if p["_id"] not in featured]
    home = [
        Section(
            type="hero",
            heading=brand["tagline"][:80],
            text=brand["description"][:300],
            image=pictures.get("hero"),
        ),
        Section(type="featured", heading="Featured", product_ids=featured[:4]),
    ]
    if len(collections) > 1:
        home.append(Section(type="collections", heading="Shop by category"))
    if banner := pictures.get("banner"):
        home.append(Section(type="banner", heading=brand["name"], image=banner))
    about = f"About {brand['name']}"[:80]
    home.append(Section(type="about", heading=about, text=brand["description"][:300]))
    options = dict.fromkeys(o["name"] for p in products for o in p.get("options", []))
    return Settings(
        brand=brand_settings(brand),
        navigation=[
            MenuItem(label="Shop all", page="products"),
            *(
                MenuItem(label=c.name[:30], page="collection", collection=c.slug)
                for c in collections[:4]
            ),
            MenuItem(label="About", page="about"),
        ],
        collections=collections,
        home=home,
        catalog=CatalogSettings(
            filters=[
                Filter(kind="category"),
                Filter(kind="price"),
                *(Filter(kind="option", name=name) for name in list(options)[:3]),
            ]
        ),
        pages=Pages(
            about_heading=about,
            about_text=brand["description"],
            notices=[TEST_NOTICE],
        ),
        commerce=Commerce(currency=products[0]["currency"], delivery_area=delivery_area),
        footer=brand["tagline"],
    )


def schema() -> dict[str, Any]:
    return Settings.model_json_schema()


if __name__ == "__main__":
    SCHEMA_FILE.write_text(json.dumps(schema(), indent=2) + "\n", "utf-8", newline="\n")
