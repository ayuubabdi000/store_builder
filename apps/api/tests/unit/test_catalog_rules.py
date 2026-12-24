"""Prices, filters, options, sizes, and claims (FR-046, FR-047)."""

import json
from pathlib import Path
from typing import Any

import pytest

from store_builder.agents.product import Written, without_claims
from store_builder.marketplace.base import Candidate, Listing
from store_builder.marketplace.catalog import (
    MAX_VARIANTS,
    PLACEHOLDERS,
    attributes_of,
    avoided_words,
    combine,
    exchange_rate,
    has_size,
    is_worn,
    options_of,
    placeholder_for,
    read_sizes,
    suggest_price,
    suitable,
    unsupported_claims,
    untranslated,
)


def listing(**changes: Any) -> Listing:
    return Listing.model_validate(
        {
            "marketplace": "alibaba",
            "listing_id": "1",
            "title": "Cotton t-shirt",
            "price_minor": 500,
            "currency": "USD",
            "min_quantity": 10,
            **changes,
        }
    )


@pytest.mark.parametrize(
    ("cost", "lowest", "price"),
    [(595, 800, 1785), (233, 800, 800), (65, 500, 500), (1118, 2000, 3354)],
)
def test_prices_follow_the_example_in_the_design(cost: int, lowest: int, price: int) -> None:
    assert suggest_price(cost, "USD", "USD", lowest) == price


def test_prices_in_other_currencies() -> None:
    assert exchange_rate("CNY", "USD") and suggest_price(6711, "CNY", "USD") == 3000
    assert suggest_price(100, "USD", "KES") == 39060
    assert suggest_price(100, "XXX", "USD") is None


def test_filters() -> None:
    def item(number: int, **changes: Any) -> Candidate:
        base = {"listing_id": str(number), "title": f"Shirt {number}", "supplier_name": "A"}
        return listing(**{**base, **changes})

    kept = suitable(
        [
            item(1),
            item(1),
            item(2, title="SHIRT 1"),  # the same product listed twice by one supplier
            item(3, title="Shirt 1", supplier_name="B"),
            item(4, price_minor=None),
            item(5, min_quantity=500),
            item(6, price_minor=5000),
            item(7, min_quantity=None),
            item(8, currency="XXX"),
        ],
        "USD",
        highest_minor=4000,
        max_quantity=20,
    )
    assert [c.listing_id for c in kept] == ["1", "3", "7"]


def test_facts_get_standard_names_and_private_ones_are_left_out() -> None:
    found = listing(
        attributes=[
            {"name": "fabric", "value": "Cotton"},
            {"name": "main material", "value": "Polyester"},  # a second value does not replace it
            {"name": "Brand Name", "value": "Acme"},
            {"name": "Place of Origin", "value": "Guangdong"},
            {"name": "季节", "value": "夏季"},
            {"name": "版型", "value": "宽松"},
            {"name": "neck line", "value": "Round"},
        ]
    )
    assert untranslated(found) == ["季节", "夏季", "宽松"]
    facts = attributes_of(found, {"宽松": "Loose", "季节": "Season"})
    assert facts == [
        {"name": "Material", "value": "Cotton"},
        {"name": "Fit", "value": "Loose"},
        {"name": "Neck line", "value": "Round"},
    ]


def test_facts_as_real_suppliers_write_them() -> None:
    found = listing(
        attributes=[
            {"name": "Fabric Type", "value": "Knitted"},  # not what it is made of
            {"name": "Fabric", "value": "Jersey"},
            {"name": "Material", "value": "100% Cotton"},
            {"name": "Printing Methods", "value": "Customization"},
            {"name": "Size", "value": "Accept Customized Size"},
            {"name": "Colors", "value": "Black, white"},  # an option says it better
            {"name": "Needle detection", "value": "Yes"},
            {"name": "Product name", "value": "Mens T-Shirt"},
            {"name": "Shipping", "value": "By sea"},
            {"name": "货号", "value": "B22"},
            {"name": "主面料成分", "value": "棉"},
        ],
        options=[{"name": "颜色", "values": ["灰色"]}],
    )
    assert attributes_of(found, {"货号": "Item number", "棉": "Cotton"}) == [
        {"name": "Fabric Type", "value": "Knitted"},
        {"name": "Material", "value": "100% Cotton"},
    ]
    assert untranslated(found) == ["灰色", "棉"]  # options first, and nothing private


def test_options_come_only_from_the_listing() -> None:
    assert options_of(listing(), {}) == ([], [])
    found = listing(
        options=[
            {"name": "颜色", "values": ["黑色", "Red", "Blue"]},
            {"name": "尺码", "values": ["S", "M"]},
        ],
        variants=[
            {"choices": ["黑色", "S"], "price_minor": 700},
            {"choices": ["Red", "M"]},
            {"choices": ["Red"]},
            {"choices": ["Pink", "M"]},
        ],
    )
    options, variants = options_of(found, {"黑色": "Black"})
    assert options == [
        {"name": "Color", "values": ["Black", "Red"]},  # Blue cannot be ordered
        {"name": "Size", "values": ["S", "M"]},
    ]
    assert variants == [
        {"choices": {"Color": "Black", "Size": "S"}, "price_minor": 700},
        {"choices": {"Color": "Red", "Size": "M"}, "price_minor": None},
    ]
    assert has_size(options)


def test_versions_stay_within_the_limit() -> None:
    options, every = combine(
        [
            {"name": "Size", "values": ["S", "M", "L", "XL"]},
            {"name": "Color", "values": [str(n) for n in range(40)]},
        ]
    )
    assert len(every) <= MAX_VARIANTS and len(options[0]["values"]) == 4


@pytest.mark.parametrize(
    ("answer", "sizes"),
    [
        ("S, M, L", ["S", "M", "L"]),
        ("s to xl", ["S", "M", "L", "XL"]),
        ("38 to 41", ["38", "39", "40", "41"]),
        ("38-40", ["38", "39", "40"]),
        ("One size", ["One size"]),
        ("S and M and S", ["S", "M"]),
        ("", []),
        ("I really do not know yet", []),
        ("1 to 900", []),
    ],
)
def test_reading_sizes(answer: str, sizes: list[str]) -> None:
    assert read_sizes(answer) == sizes


def test_what_needs_a_size() -> None:
    for text in ("Oversized cotton t-shirt", "Knit sneakers", "女装连衣裙", "Summer dresses"):
        assert is_worn(text), text
    for text in ("Beeswax candle", "Laptop sleeve case", "Tote bag"):
        assert not is_worn(text), text


def test_claims_must_be_in_the_listing() -> None:
    source = listing(title="100% combed cotton t-shirt 防水")
    assert unsupported_claims("An organic cotton shirt", source) == ["organic"]
    assert unsupported_claims("A waterproof shirt of 100% cotton", source) == []
    assert unsupported_claims("Weighs 180 grams", source) == ["180"]
    assert unsupported_claims("Free delivery and a warranty", source) == [
        "warranty",
        "free delivery",
    ]


def test_only_the_false_part_of_a_text_is_removed() -> None:
    source = listing(title="Linen shirt")
    texts = [
        ("Soft Cotton Shirt", "A soft linen shirt. Made of organic cotton. Easy to wear."),
        ("Shirt of 100% cotton", "Pure cotton."),
        ("Soft shirt", "A shirt. Two plain sentences."),
    ]
    items = [
        Written(id=f"p{number}", name=name, description=text)
        for number, (name, text) in enumerate(texts, start=1)
    ]
    fixed = without_claims(items, {item.id: source for item in items}).products
    assert [item.name for item in fixed] == ["Soft Shirt", "Shirt", "Soft shirt B"]
    assert fixed[0].description == "A soft linen shirt. Easy to wear."
    assert fixed[1].description.startswith("Shirt.")
    assert fixed[2].description == "A shirt."
    for item in fixed:
        assert unsupported_claims(f"{item.name} {item.description}", source) == []


def test_avoided_words_are_whole_words() -> None:
    assert avoided_words("A cheap, cheerful cup", ["cheap", "cheer", "luxury"]) == ["cheap"]


def test_every_placeholder_has_a_picture() -> None:
    folder = Path(__file__).resolve().parents[4] / "storefront/public/products"
    images = json.loads((folder / "manifest.json").read_text())["images"]
    assert {image["ref"] for image in images} == {*PLACEHOLDERS, "general"}
    assert all(image["alt"] and (folder / image["file"]).is_file() for image in images)
    assert placeholder_for("Shoes", "Knit sneakers") == "shoes"
    assert placeholder_for("Garden", "Gnome") == "general"
