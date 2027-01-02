"""Colors of a logo, and colors on which words can be read. It only calculates (012, FR-1109)."""

from collections import Counter
from typing import Literal

from PIL import Image

from store_builder.agents.brand import READABLE, contrast

Tone = Literal["light", "dark", "mixed"]
WHITE = "#ffffff"
TEXT = "#1d2320"
MOST = 3
STRONG = 40  # how far a color is from gray, of 255
VISIBLE = 128
LIGHT, DARK = 0.7, 0.2  # how bright a part of a logo is, from 0 to 1
MUCH = 0.15  # of what can be seen


def code(parts: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(part):02x}" for part in parts)


def _parts(color: str) -> tuple[float, float, float]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def mix(color: str, other: str, share: float) -> str:
    """`share` of the first color, and the rest of the other one."""
    one, two = _parts(color), _parts(other)
    red, green, blue = (a * share + b * (1 - share) for a, b in zip(one, two, strict=True))
    return code((red, green, blue))


def surface_of(primary: str) -> str:
    return mix(primary, WHITE, 0.05)


def readable(color: str) -> str:
    """The same color, or a darker one of the same kind, so that words are easy to read."""
    found, share = color.lower(), 1.0
    while min(contrast(found, WHITE), contrast(found, surface_of(found))) < READABLE:
        share -= 0.02
        found = mix(color, "#000000", max(share, 0))
    return found


def _brightness(color: tuple[int, int, int]) -> float:
    red, green, blue = color
    return (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255


def _seen(logo: Image.Image) -> list[tuple[int, int, int]]:
    small = logo.convert("RGBA")
    small.thumbnail((64, 64), Image.Resampling.NEAREST)  # without mixed colors at edges
    raw = small.tobytes()
    pixels = (raw[at : at + 4] for at in range(0, len(raw), 4))
    return [(one[0], one[1], one[2]) for one in pixels if one[3] >= VISIBLE]


def colors_of(logo: Image.Image) -> list[str]:
    """Its strongest colors, the most frequent one first. None for a logo in black or gray."""
    groups: dict[tuple[int, int, int], Counter[int]] = {}
    for red, green, blue in _seen(logo):
        if max(red, green, blue) - min(red, green, blue) < STRONG:
            continue
        sums = groups.setdefault((red >> 6, green >> 6, blue >> 6), Counter())
        sums.update({0: red, 1: green, 2: blue, 3: 1})
    often = sorted(groups.items(), key=lambda one: (-one[1][3], one[0]))
    found = [readable(code((s[0] / s[3], s[1] / s[3], s[2] / s[3]))) for _, s in often]
    return list(dict.fromkeys(found))[:MOST]


def tone_of(logo: Image.Image) -> Tone:
    """Whether a see-through logo could be lost on a light or on a dark page."""
    see_through = sum(logo.convert("RGBA").getchannel("A").histogram()[:VISIBLE])
    if not see_through:
        return "mixed"  # it brings its own background
    seen = [_brightness(one) for one in _seen(logo)]
    light = sum(one > LIGHT for one in seen) >= MUCH * len(seen)
    dark = sum(one < DARK for one in seen) >= MUCH * len(seen)
    return "mixed" if light == dark else "light" if light else "dark"


def needs_plate(tone: Tone, background: str) -> bool:
    """Then the logo stands on a plate in the color of the text, which is the opposite."""
    on_light = contrast(background, "#000000") > contrast(background, WHITE)
    return tone == ("light" if on_light else "dark")
