"""Colors of a logo, and words that stay readable on them (012, FR-1108, FR-1109)."""

import pytest
from PIL import Image, ImageDraw

from store_builder.agents.brand import look_problems
from store_builder.own.branding import changed_brand, own_brand
from store_builder.own.colors import colors_of, needs_plate, readable, tone_of

CLEAR = (0, 0, 0, 0)


def logo(*parts: str | tuple[int, ...], behind: str | tuple[int, ...] = CLEAR) -> Image.Image:
    """Bars in these colors, the first one the widest."""
    picture = Image.new("RGBA", (400, 200), behind)
    draw, left = ImageDraw.Draw(picture), 20
    for number, color in enumerate(parts):
        width = 160 // (number + 1)
        draw.rectangle((left, 40, left + width, 160), fill=color)
        left += width + 10
    return picture


def test_the_strongest_colors_the_most_frequent_first() -> None:
    four = colors_of(logo("#0b5fa5", "#a33030", "#1f6b4a", "#5a2d82"))
    assert four == ["#0b5fa5", "#a33030", "#1f6b4a"]
    assert colors_of(logo("#0b5fa5")) == colors_of(logo("#0b5fa5", behind="white"))


def test_black_gray_and_white_suggest_nothing() -> None:
    assert colors_of(logo("#111111", "#888888", "#ffffff")) == []


@pytest.mark.parametrize(
    "color",
    ["#ffff00", "#ffffff", "#ffe4e1", "#7fff00", "#0b5fa5", "#000000", "#ff69b4", "#FFA500"],
)
def test_every_color_gives_a_brand_that_can_be_read(color: str) -> None:
    look = own_brand("Hodan Fashion", "Dresses", color).look
    assert look_problems(look.colors.model_dump(), look.font) == {}


def test_a_dark_color_stays_and_a_light_one_keeps_its_kind() -> None:
    assert readable("#0B5FA5") == "#0b5fa5"
    darker = readable("#ffd700")
    red, green, blue = (int(darker[i : i + 2], 16) for i in (1, 3, 5))
    assert red > green > blue and red < 200  # still a yellow, only darker


@pytest.mark.parametrize(
    ("picture", "tone", "on_white", "on_black"),
    [
        (logo("#ffffff"), "light", True, False),
        (logo("#111111"), "dark", False, True),
        (logo("#ffffff", "#111111"), "mixed", False, False),
        (logo("#ffffff", behind="#a33030"), "mixed", False, False),  # it has its own background
        (logo("#ffffff", "#c04040"), "light", True, False),  # white words beside a red sign
    ],
)
def test_a_plate_only_where_a_logo_would_be_lost(
    picture: Image.Image, tone: str, on_white: bool, on_black: bool
) -> None:
    found = tone_of(picture)
    assert found == tone
    assert (needs_plate(found, "#fffaf3"), needs_plate(found, "#14110f")) == (on_white, on_black)


def test_a_change_leaves_what_was_written_elsewhere() -> None:
    before = {"business_name": "Hodan", "description": "Dresses"}
    first = own_brand("Hodan", "Dresses", "#0b5fa5")
    written = first.model_copy(update={"tagline": "Made to be worn"})
    now = changed_brand(written, before, "Hodan Fashion", "Dresses and bags", None)
    assert (now.name, now.tagline) == ("Hodan Fashion", "Made to be worn")
    assert now.description == "Hodan Fashion: Dresses and bags"
    assert now.look == first.look
