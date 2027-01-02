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
from store_builder.agents.schemas import (
    REAL_NOTICES,
    TEST_NOTICES,
    Colors,
    Line,
    Name,
    Phrase,
    Strict,
    Text,
    notice_of,
)
from store_builder.commerce.selling import is_real
from store_builder.core.database import Record

SCHEMA_VERSION = 1
SCHEMA_FILE = Path(__file__).resolve().parents[5] / "storefront" / "config.schema.json"
Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=100)]
Heading = Annotated[Line, Field(min_length=1, max_length=80)]
Label = Annotated[Line, Field(min_length=1, max_length=30)]
Short = Annotated[Text, Field(max_length=300)]
Body = Annotated[Text, Field(max_length=1000)]
Sort = Literal["featured", "newest", "price_low", "price_high", "name"]


class Brand(Strict):
    name: Annotated[Line, Field(min_length=1, max_length=80)]
    tagline: Annotated[Line, Field(min_length=1, max_length=160)]
    description: Annotated[Text, Field(min_length=1, max_length=1000)]
    colors: Colors
    font: Name


class MenuItem(Strict):
    label: Label
    page: Literal["home", "products", "collection", "about"]
    collection: Slug | None = None  # only for a collection


class Collection(Strict):
    """Holds a whole category, or chosen products."""

    slug: Slug
    name: Name
    intro: Short = ""
    category: Name | None = None
    product_ids: list[UUID] = Field(default_factory=list, max_length=100)


class Picture(Strict):
    id: UUID
    alt: Phrase


LookName = Literal["strong", "soft", "calm"]


class Logo(Strict):
    """In place of the name at the top. Its text for screen readers is the name."""

    id: UUID
    width: int = Field(ge=1, le=800)
    height: int = Field(ge=1, le=400)
    plate: bool = False  # it would be hard to see on the background without one


class Section(Strict):
    type: Literal["hero", "featured", "collections", "banner", "about"]
    heading: Heading
    text: Short = ""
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


class StoreConfig(Strict):
    schema_version: Literal[1] = 1
    brand: Brand
    navigation: list[MenuItem] = Field(min_length=1, max_length=7)
    collections: list[Collection] = Field(min_length=1, max_length=12)
    home: list[Section] = Field(min_length=1, max_length=5)
    catalog: CatalogSettings
    pages: Pages
    commerce: Commerce
    footer: Short = ""
    language: Literal["en", "so"] = "en"  # of all words that are not the owner's own
    real: bool = False  # whether it takes real orders, once the operator has said yes
    listed: bool = False  # whether search engines may show it. Never for a test store.
    # Left out completely if there is none, as in all settings from before (012, FR-1129).
    logo: Logo | None = Field(default=None, exclude_if=lambda logo: logo is None)
    # One of three ready-made looks. Without one, it is the standard design. The same holds for it.
    look: LookName | None = Field(default=None, exclude_if=lambda look: look is None)


def _members(collection: Collection, products: Sequence[Record]) -> set[UUID]:
    chosen = set(collection.product_ids)
    return {
        p["_id"] for p in products if p["_id"] in chosen or p["category"] == collection.category
    }


def config_problems(config: StoreConfig, products: Sequence[Record]) -> list[str]:
    """What the schema cannot see. `products` are the approved ones of this store."""
    known = {product["_id"] for product in products}
    categories = {product["category"] for product in products}
    slugs = [collection.slug for collection in config.collections]
    problems = []
    if len(set(slugs)) != len(slugs):
        problems.append("collections: give each one a different address.")
    reached: set[UUID] = set()
    for collection in config.collections:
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
    for item in config.navigation:
        if (item.page == "collection") != (item.collection is not None):
            problems.append(f'navigation: "{item.label}" must name a collection only if it is one.')
        elif item.collection and item.collection not in slugs:
            problems.append(f'navigation: "{item.label}" goes to an unknown collection.')
    if all(item.page != "products" for item in config.navigation):
        problems.append("navigation: add a link to all products.")
    types = [section.type for section in config.home]
    if len(set(types)) != len(types):
        problems.append("home: use each section once.")
    for section in config.home:
        if not set(section.product_ids) <= known:
            problems.append(f"home.{section.type}: it has an unknown product.")
        if section.type == "featured" and not section.product_ids:
            problems.append("home.featured: choose at least one product.")
    choices = {
        "option": {option["name"] for p in products for option in p.get("options", [])},
        "attribute": {fact["name"] for p in products for fact in p.get("attributes", [])},
    }
    for one in config.catalog.filters:
        if (one.kind in choices) != (one.name is not None):
            problems.append(f"catalog.filters: {one.kind} has a wrong name.")
        elif one.name and one.name not in choices[one.kind]:
            problems.append(f'catalog.filters: no product has "{one.name}".')
    if any(product["currency"] != config.commerce.currency for product in products):
        problems.append("commerce.currency: it must be the currency of the products.")
    needed = notice_of(config.language, config.real)
    wrong = {*TEST_NOTICES.values(), *REAL_NOTICES.values()} - {needed}
    if needed not in config.pages.notices or wrong & set(config.pages.notices):
        what = "you pay the owner directly" if config.real else "this is a test store"
        problems.append(f"pages.notices: shoppers must see that {what}.")
    look = look_problems(config.brand.colors.model_dump(), config.brand.font)
    return problems + [f"brand.{name}: {text}" for name, text in look.items()]


def brand_settings(brand: Record) -> Brand:
    """Copied from the approved brand by code, so that no agent retypes it."""
    return Brand.model_validate(
        {key: brand[key] for key in ("name", "tagline", "description", "colors", "font")}
    )


# The usual words for pages that every store has. A menu may have others, which nobody changes.
MENU = {
    "en": {"home": "Home", "products": "Shop all", "about": "About"},
    "so": {"home": "Bogga hore", "products": "Dhammaan alaabta", "about": "Ku saabsan"},
}
ALSO_USUAL = {"en": {"all", "all products", "shop", "about us"}, "so": set[str]()}


def _in_language(item: MenuItem, language: Literal["en", "so"]) -> MenuItem:
    other = "en" if language == "so" else "so"
    usual = {word.casefold() for word in MENU[other].values()} | ALSO_USUAL[other]
    if item.page == "collection" or item.label.casefold() not in usual:
        return item
    return item.model_copy(update={"label": MENU[language][item.page]})


def with_choices(settings: StoreConfig, about: Record) -> StoreConfig:
    """The owner's language, with the notice in it, and whether search engines may come."""
    language: Literal["en", "so"] = about.get("language", "en")
    ours = {*TEST_NOTICES.values(), *REAL_NOTICES.values()}
    others = [one for one in settings.pages.notices if one not in ours]
    real = is_real(about)
    pages = settings.pages.model_copy(update={"notices": [notice_of(language, real), *others]})
    listed = real and bool(about.get("listed"))
    menu = [_in_language(item, language) for item in settings.navigation]
    changes = {
        "language": language,
        "real": real,
        "listed": listed,
        "pages": pages,
        "navigation": menu,
        "look": about.get("look"),
    }
    return settings.model_copy(update=changes)


def schema() -> dict[str, Any]:
    return StoreConfig.model_json_schema()


if __name__ == "__main__":
    SCHEMA_FILE.write_text(json.dumps(schema(), indent=2) + "\n", "utf-8", newline="\n")
