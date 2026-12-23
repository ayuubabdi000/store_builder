"""Which colors and fonts a brand may use (FR-013)."""

import pytest

from store_builder.agents.brand import contrast, look_problems
from store_builder.models_gateway.stand_in import LOOKS
from tests.fakes.coding_model import BRAND

GOOD = BRAND["look"]["colors"]


def test_contrast_matches_known_values() -> None:
    assert contrast("#000000", "#FFFFFF") == pytest.approx(21)
    assert contrast("#777777", "#777777") == 1
    # The two greys on each side of the limit on white.
    assert contrast("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)


@pytest.mark.parametrize(
    ("changes", "font", "wrong"),
    [
        ({}, "Lora", set()),
        ({"text": "#777777"}, "Lora", {"text"}),
        ({"primary": "#ffd166"}, "Lora", {"primary"}),
        ({"surface": "#2b1d14"}, "Lora", {"text", "primary"}),
        ({"background": "#555555", "surface": "#ffffff"}, "Lora", {"text", "primary"}),
        ({"background": "#ffffff", "text": "#767676", "accent": "#767676"}, "Lora", {"text"}),
        ({}, "Comic Sans", {"font"}),
    ],
)
def test_unreadable_colors_and_unknown_fonts(changes: dict, font: str, wrong: set) -> None:
    assert set(look_problems({**GOOD, **changes}, font)) == wrong


def test_a_dark_brand_is_allowed() -> None:
    dark = {
        "background": "#101418",
        "surface": "#1b2229",
        "text": "#f4f4f4",
        "primary": "#ffd166",
        "accent": "#ff8a5c",
    }
    assert look_problems(dark, "Inter") == {}


def test_accent_needs_one_readable_color() -> None:
    middle = {**GOOD, "background": "#ffffff", "text": "#5f5f5f", "accent": "#a0a0a0"}
    assert set(look_problems(middle, "Lora")) >= {"accent"}


def test_example_looks_follow_the_rules() -> None:
    names = ("background", "surface", "text", "primary", "accent")
    for look in LOOKS:
        assert look_problems(dict(zip(names, look, strict=False)), look[5]) == {}
