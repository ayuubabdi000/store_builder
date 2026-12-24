"""A store's settings are data that is checked before it is saved (FR-020)."""

import json
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from store_builder.commerce.store_config import (
    SCHEMA_FILE,
    Settings,
    config_problems,
    schema,
    standard_settings,
)

BRAND = {
    "name": "Golden Hive",
    "tagline": "Light from the hive",
    "description": "Beeswax candles.",
    "colors": {
        "background": "#ffffff",
        "surface": "#fff8e7",
        "text": "#2b1d14",
        "primary": "#7a4a00",
        "accent": "#f2b84b",
    },
    "font": "Lora",
}


def product(name: str, category: str, **more: Any) -> dict[str, Any]:
    options = [{"name": "Size", "values": ["S", "M"]}] if category == "Tops" else []
    facts = [{"name": "Material", "value": "Cotton"}]
    base = {"_id": uuid4(), "name": name, "category": category, "currency": "USD"}
    return {**base, "options": options, "attributes": facts, **more}


GOODS = [product("Shirt", "Tops"), product("Hoodie", "Tops"), product("Tote", "Bags")]


def change(**changes: Any) -> Settings:
    settings = standard_settings(BRAND, GOODS, []).model_dump()
    return Settings.model_validate({**settings, **changes})


def test_the_schema_file_is_current() -> None:
    saved = json.loads(SCHEMA_FILE.read_text("utf-8"))
    assert saved == schema(), "Run: uv run python -m store_builder.commerce.store_config"


def test_the_example_store_is_valid() -> None:
    Settings.model_validate_json((SCHEMA_FILE.parent / "store.config.json").read_text("utf-8"))


def test_the_standard_store_is_complete() -> None:
    hero = {"_id": uuid4(), "kind": "hero", "alt": "Candles", "current": True}
    banner = {**hero, "_id": uuid4(), "kind": "banner"}
    settings = standard_settings(BRAND, GOODS, [hero, banner])
    assert config_problems(settings, GOODS) == []
    kinds = [section.type for section in settings.home]
    assert kinds == ["hero", "featured", "collections", "banner", "about"]
    assert settings.home[0].image and settings.home[0].image.id == hero["_id"]
    # One from each category first.
    assert settings.home[1].product_ids == [GOODS[0]["_id"], GOODS[2]["_id"], GOODS[1]["_id"]]
    assert [c.slug for c in settings.collections] == ["tops", "bags"]
    assert any(f.name == "Size" for f in settings.catalog.filters)
    assert Settings.model_validate_json(settings.model_dump_json()) == settings


def test_many_or_strange_categories_still_work() -> None:
    names = [f"Kind {n}" for n in range(14)] + ["靴子", "包"]
    many = [product(f"Thing {n}", name) for n, name in enumerate(names)]
    assert config_problems(standard_settings(BRAND, many, []), many) == []


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"collections": [{"slug": "tops", "name": "Tops", "category": "Tops"}]}, "in none: Tote"),
        ({"collections": [{"slug": "x", "name": "X", "category": "Shoes"}]}, "no such category"),
        (
            {"collections": [{"slug": "x", "name": "X", "product_ids": [uuid4()]}]},
            "unknown product",
        ),
        (
            {"navigation": [{"label": "Shoes", "page": "collection", "collection": "shoes"}]},
            "goes to",
        ),
        ({"navigation": [{"label": "About", "page": "about"}]}, "link to all products"),
        ({"home": [{"type": "featured", "heading": "New", "product_ids": [uuid4()]}]}, "unknown"),
        ({"home": [{"type": "hero", "heading": "A"}, {"type": "hero", "heading": "B"}]}, "once"),
        ({"catalog": {"filters": [{"kind": "option", "name": "Color"}]}}, 'no product has "Color"'),
        ({"catalog": {"filters": [{"kind": "option"}]}}, "wrong name"),
        ({"commerce": {"currency": "KES"}}, "currency"),
        ({"pages": {"about_heading": "A", "about_text": "", "notices": ["Hi"]}}, "test store"),
        ({"brand": {**BRAND, "font": "Comic Sans"}}, "brand.font"),
    ],
)
def test_problems_are_named(changes: dict[str, Any], problem: str) -> None:
    assert any(problem in found for found in config_problems(change(**changes), GOODS))


def test_code_and_payments_are_never_settings() -> None:
    for changes in (
        {"script": "alert(1)"},
        {"commerce": {"currency": "USD", "checkout": "card"}},
        {"collections": [{"slug": "../admin", "name": "X", "category": "Tops"}]},
    ):
        with pytest.raises(ValidationError):
            change(**changes)
