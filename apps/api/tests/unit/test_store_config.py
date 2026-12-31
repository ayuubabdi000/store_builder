"""A store's configuration are data that is checked before it is saved (FR-020)."""

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from store_builder.agents.schemas import REAL_NOTICES, TEST_NOTICES
from store_builder.agents.store_builder_agent import Arrangement, build_config, question
from store_builder.commerce.store_config import (
    SCHEMA_FILE,
    StoreConfig,
    config_problems,
    schema,
    with_choices,
)
from store_builder.models_gateway.stand_in import _arrange

RECORDED = Path(__file__).resolve().parents[1] / "recorded" / "store_settings.json"
BRAND: dict[str, Any] = {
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
    "tone": {"tone": "warm", "use": ["glow"], "avoid": ["cheap"]},
}
SPEC = {
    "identity": {"language": "English", "customers": "People at home", "positioning": "Local"},
    "commerce": {"delivery_area": "Nairobi"},
}


def product(name: str, category: str, **more: Any) -> dict[str, Any]:
    options = [{"name": "Size", "values": ["S", "M"]}] if category == "Tops" else []
    facts = [{"name": "Material", "value": "Cotton"}]
    base = {"_id": uuid4(), "name": name, "category": category, "currency": "USD"}
    base |= {"price_minor": 1000 + len(name)}
    return {**base, "options": options, "attributes": facts, **more}


GOODS = [product("Shirt", "Tops"), product("Hoodie", "Tops"), product("Tote", "Bags")]


def arranged(products: list[dict[str, Any]], *images: dict[str, Any]) -> StoreConfig:
    """What the stand-in model makes of these products."""
    plan = Arrangement.model_validate(_arrange(question(SPEC, BRAND, products, images)))
    config, problems = build_config(plan, SPEC, BRAND, products, images)
    assert problems == []
    return config


def change(**changes: Any) -> StoreConfig:
    settings = arranged(GOODS).model_dump()
    return StoreConfig.model_validate({**settings, **changes})


def test_the_schema_file_is_current() -> None:
    saved = json.loads(SCHEMA_FILE.read_text("utf-8"))
    assert saved == schema(), "Run: uv run python -m store_builder.commerce.store_config"


def test_the_example_store_is_valid() -> None:
    StoreConfig.model_validate_json((SCHEMA_FILE.parent / "store.config.json").read_text("utf-8"))


def test_settings_from_before_stay_the_same() -> None:
    """Letter by letter, so that an older storefront still accepts them (012, FR-1129)."""
    for one in json.loads(RECORDED.read_text("utf-8")):
        assert StoreConfig.model_validate(one).model_dump(mode="json") == one


def test_a_plain_arrangement_is_complete() -> None:
    hero = {"_id": uuid4(), "kind": "hero", "alt": "Candles", "current": True}
    banner = {**hero, "_id": uuid4(), "kind": "banner"}
    settings = arranged(GOODS, hero, banner)
    kinds = [section.type for section in settings.home]
    assert kinds == ["hero", "featured", "collections", "banner", "about"]
    assert settings.home[0].image and settings.home[0].image.id == hero["_id"]
    # One from each category first.
    assert settings.home[1].product_ids == [GOODS[0]["_id"], GOODS[2]["_id"], GOODS[1]["_id"]]
    assert [c.slug for c in settings.collections] == ["tops", "bags"]
    assert any(f.name == "Size" for f in settings.catalog.filters)
    assert StoreConfig.model_validate_json(settings.model_dump_json()) == settings


def test_many_or_strange_categories_still_work() -> None:
    names = [f"Kind {n}" for n in range(14)] + ["靴子", "包"]
    many = [product(f"Thing {n}", name) for n, name in enumerate(names)]
    assert len(arranged(many).collections) == 12


def test_a_forgotten_category_gets_its_own_collection() -> None:
    answer = _arrange(question(SPEC, BRAND, GOODS, []))
    answer["collections"] = [{"name": "Shirts", "products": ["p1", "p2"]}]
    answer["menu"] = [{"label": "All", "goes_to": "products"}]
    config, problems = build_config(Arrangement.model_validate(answer), SPEC, BRAND, GOODS, [])
    assert problems == []
    assert [(c.name, c.category) for c in config.collections] == [
        ("Shirts", "Tops"),
        ("Bags", "Bags"),
    ]
    assert [item.label for item in config.navigation] == ["All", "Bags"]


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
        ({"brand": {**arranged(GOODS).brand.model_dump(), "font": "Comic Sans"}}, "brand.font"),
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


def test_a_store_changes_its_language_and_back() -> None:
    first = arranged(GOODS)
    own = [*first.navigation, first.navigation[-1].model_copy(update={"label": "Our story"})]
    first = first.model_copy(update={"navigation": own})
    assert with_choices(first, {}) == first  # nothing changes without a choice
    somali = with_choices(first, {"language": "so", "listed": True})
    assert somali.language == "so" and somali.pages.notices == [TEST_NOTICES["so"]]
    assert somali.listed is False  # search engines never show a test store
    labels = [item.label for item in somali.navigation]
    assert "Dhammaan alaabta" in labels and "Ku saabsan" in labels
    assert "Shop all" not in labels and "About" not in labels
    # The owner's own words stay, and nothing else changes.
    assert "Our story" in labels and somali.home == first.home
    assert config_problems(somali, GOODS) == []
    assert with_choices(somali, {"language": "en"}) == first
    assert with_choices(first, {"listed": True, "real": {"state": "given"}}).listed is True


def test_only_a_real_store_loses_the_test_notice() -> None:
    first = arranged(GOODS)
    for state in ("asked", "refused", "stopped"):
        assert with_choices(first, {"real": {"state": state}}) == first
    real = with_choices(first, {"real": {"state": "given"}, "language": "so"})
    assert real.real and real.pages.notices == [REAL_NOTICES["so"]]
    assert config_problems(real, GOODS) == []
    # A store cannot say one thing and be the other.
    for wrong in (
        real.model_copy(update={"real": False}),
        first.model_copy(update={"real": True}),
        change(
            pages={
                **first.pages.model_dump(),
                "notices": [*first.pages.notices, REAL_NOTICES["en"]],
            }
        ),
    ):
        assert any("notices" in problem for problem in config_problems(wrong, GOODS))
    assert with_choices(real, {}) == first  # stopped again
