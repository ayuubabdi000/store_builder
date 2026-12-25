"""A picture must show the product that is sold. The examples come from the first real store."""

from typing import Any

import pytest

from store_builder.images.prompts import NO_TEXT, SETTING, describe, looks_like
from store_builder.images.storage import SIZES

BRAND = {
    "name": "Honeywick",
    "description": "Honeywick sells candles.",
    "colors": {"primary": "#8a5a12", "accent": "#f2c14e"},
    "details": {"style_words": ["warm", "calm"]},
}


def product(name: str, description: str = "", **changes: Any) -> dict[str, Any]:
    facts = changes.pop("facts", {})
    options = changes.pop("options", {})
    return {
        "name": name,
        "category": "Candles",
        "description": description,
        "attributes": [{"name": n, "value": v} for n, v in facts.items()],
        "options": [{"name": n, "values": v} for n, v in options.items()],
        **changes,
    }


def test_only_what_can_be_seen_is_described() -> None:
    text = looks_like(
        product(
            "Spiral candles",
            "Candles in a spiral twist shape. They are available in seven colors: yellow and red. "
            "They suit parties and weddings. They burn for 8 hours.",
            facts={"Material": "Beeswax", "Burning time": "8 hours", "Shape": "Spiral"},
            options={"Color": ["Yellow", "Red"], "Scent": ["Lavender"]},
        )
    )
    for part in ("Spiral candles", "spiral twist shape", "Material: Beeswax", "Color: Yellow"):
        assert part in text
    for hidden in ("seven colors", "Red", "weddings", "hours", "Lavender"):
        assert hidden not in text


@pytest.mark.parametrize(
    ("name", "size", "words"),
    [
        ("Stick candle", "0.5*0.5*6cm", "about 12 times as long as it is wide"),
        ("Taper candle", "2.2 x 20 cm", "about 9 times as long as it is wide"),
        ("Pillar candle", "5*5*10CM", ""),
        ("Blanket", "150*200*0.5cm", ""),  # flat, not slender
        ("Ribbon", "300 x 2 cm", "about 150 times as long as it is wide"),
        ("Shirt", "S", ""),
        ("Ring", "0*5cm", ""),
    ],
)
def test_long_and_thin_things_stay_long_and_thin(name: str, size: str, words: str) -> None:
    text = looks_like(product(name, options={"Size": [size]}))
    assert (words in text) if words else ("times as long" not in text)


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("Candles, 10-Piece Set", "exactly 10 pieces"),
        ("Candle Gift Set of 2", "exactly 2 pieces"),
        ("Socks, 3 pack", "exactly 3 pieces"),
        ("Candle Set of Three", "exactly 3 pieces"),
        ("Pins, 200 pcs", "many pieces"),
        ("Beeswax candle", ""),
        ("Stickers, 0 pcs", ""),
        ("Candle, 1 piece", ""),
    ],
)
def test_a_set_shows_its_pieces(name: str, words: str) -> None:
    text = looks_like(product(name))
    assert words in text.casefold() and (words or "pieces" not in text)


def test_the_pieces_of_a_gift_set_may_differ() -> None:
    assert "alike" not in looks_like(product("Gift Set of 3 with candle, soap, and matches"))


def test_all_products_get_the_same_setting() -> None:
    one = describe("product", BRAND, [product("Beeswax candle")], "")
    other = describe("product", None, [product("Linen shirt")], "On a wooden table")
    assert SETTING in one and NO_TEXT in one
    assert "warm" not in one  # a mood would color the product too
    # The owner's own wish comes instead of the usual setting.
    assert "On a wooden table" in other and SETTING not in other


@pytest.mark.parametrize("kind", ["brand", "hero", "banner"])
def test_a_scene_describes_its_products(kind: str) -> None:
    shown = [
        product("Taper candle", facts={"Material": "Beeswax"}, options={"Size": ["2*20cm"]}),
        product("Jar candle", options={"Color": ["White", "Red"]}, category="Jars"),
        *(product(f"Other {number}", category=f"C{number}") for number in range(5)),
    ]
    text = describe(kind, BRAND, shown, "")
    assert "times as long" in text and "Color: White" in text
    assert "Other 0" in text and "Other 1" not in text  # few things, so that each one is right
    assert "middle" in text and "right side" not in text  # a store cuts off the edges


def test_pictures_have_the_shape_that_a_store_shows() -> None:
    shown = {"hero": 4 / 3, "banner": 21 / 9, "product": 1.0, "brand": 1.0}
    for kind, shape in shown.items():
        width, height = SIZES[kind]
        assert width / height == pytest.approx(shape, abs=0.02)
        assert width % 16 == height % 16 == 0 and max(width, height) <= 1536
