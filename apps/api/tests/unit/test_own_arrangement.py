"""A shop by fixed rules passes the same checks as one that the AI arranged (012, FR-1126)."""

from typing import Any
from uuid import uuid4

import pytest

from store_builder.commerce.store_config import StoreConfig, config_problems, with_choices
from store_builder.own.arranging import arrange_by_rules
from store_builder.own.branding import own_brand
from tests.unit.test_store_config import product


def brand(name: str = "Hodan Fashion", what: str = "Dresses, hijabs, and bags") -> dict[str, Any]:
    made = own_brand(name, what, "#7a2f45")
    texts = {"name": made.name, "tagline": made.tagline, "description": made.description}
    return {**texts, "colors": made.look.colors.model_dump(), "font": made.look.font}


def arranged(goods: list[dict[str, Any]], *images: dict[str, Any], **about: Any) -> StoreConfig:
    language = about.get("language", "en")
    config = with_choices(arrange_by_rules(brand(), goods, images, language), about)
    assert config_problems(config, goods) == []
    return config


@pytest.mark.parametrize("language", ["en", "so"])
@pytest.mark.parametrize("kinds", [1, 2, 5, 12, 13, 15])
@pytest.mark.parametrize("count", [1, 12, 100])
def test_any_number_of_products_and_categories(count: int, kinds: int, language: str) -> None:
    goods = [product(f"Thing {n}", f"Kind {n % kinds}") for n in range(count)]
    config = arranged(goods, language=language)
    assert len(config.collections) == min(kinds, count, 12)
    assert len(config.navigation) <= 7 and len(config.home[1].product_ids) == min(count, 8)
    assert [one.type for one in config.home][:2] == ["hero", "featured"]


@pytest.mark.parametrize("name", ["Products", "About", "Home", "More", "أحذية", "x" * 60])
def test_names_that_are_also_names_of_pages(name: str) -> None:
    goods = [product("One", name), product("Two", "Bags")]
    config = arranged(goods)
    assert any(one.page == "products" for one in config.navigation)
    assert config.collections[0].category == name


def test_two_spellings_of_a_category_are_one() -> None:
    goods = [product("One", "Bags"), product("Two", "bags"), product("Three", "Dresses")]
    config = arranged(goods)
    assert [one.name for one in config.collections] == ["Bags", "Dresses"]
    assert config.collections[0].product_ids == [goods[0]["_id"], goods[1]["_id"]]


def test_the_first_page_shows_the_whole_range() -> None:
    goods = [product(f"Dress {n}", "Dresses") for n in range(9)] + [product("Bag", "Bags")]
    shown = arranged(goods).home[1].product_ids
    assert shown[:2] == [goods[0]["_id"], goods[9]["_id"]]


def test_only_the_owners_words_and_pictures() -> None:
    hero = {"_id": uuid4(), "kind": "hero", "alt": "Shop", "current": True}
    config = arranged([product("One", "Bags")], hero, look="calm")
    assert (config.home[0].heading, config.home[0].text) == (
        "Hodan Fashion", "Dresses, hijabs, and bags",
    )  # fmt: skip
    assert config.home[0].image and config.home[0].image.id == hero["_id"]
    assert config.look == "calm"
    assert "look" not in arranged([product("One", "Bags")]).model_dump()
