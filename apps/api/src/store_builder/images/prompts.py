"""Turns brand and product data into a picture description. Code writes it, not an agent.

Tested with FLUX.2 klein: words such as "online store", a store's name, or a color code make it
draw a website with invented text. So this describes a photo, and names colors in words.
"""

import colorsys
import re
from collections.abc import Sequence

from store_builder.core.database import Record

NO_TEXT = "No text, no letters, no labels, no logos, no watermarks, and no people."
KEEP = "Change only what is asked. Keep everything else in the picture the same."
SHOWN = 4  # products in one scene
SCENES = {
    "brand": "A calm still life photo of {items}, in soft natural light.",
    "hero": "A wide lifestyle photo of {items}, grouped on the right side. The left side is a plain"
    " wall. Soft natural light.",
    "banner": "A wide and low photo of {items}, laid out in a row on a colored surface, seen from"
    " above. Soft shadows.",
}
HUES = ("red", "orange", "yellow", "green", "teal", "blue", "purple", "pink")
HUE_ENDS = (0.04, 0.11, 0.18, 0.42, 0.52, 0.70, 0.80, 0.94)


def color_word(code: str) -> str:
    red, green, blue = (int(code[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, light, strength = colorsys.rgb_to_hls(red, green, blue)
    if light > 0.94:
        return "white"
    if light < 0.1:
        return "black"
    tone = "light " if light > 0.7 else "dark " if light < 0.35 else ""
    if strength < 0.12:
        return f"{tone}gray"
    name = next((n for n, end in zip(HUES, HUE_ENDS, strict=True) if hue <= end), "red")
    return tone + name


def describe(kind: str, brand: Record | None, products: Sequence[Record], request: str) -> str:
    """`products` is the one to show, or for the store's own pictures, the products it sells."""
    parts: list[str] = []
    if kind == "product":
        product = products[0]
        facts = ", ".join(f"{a['name']}: {a['value']}" for a in product["attributes"][:6])
        parts += [
            f"A clean product photo of one {product['name']}, on a plain light background.",
            f"Category: {product['category']}.",
            product["description"][:300],
            facts and f"Details: {facts}.",
        ]
    else:
        parts.append(SCENES[kind].format(items=_items(brand, products)))
        if brand:
            colors = brand["colors"]
            first, second = color_word(colors["primary"]), color_word(colors["accent"])
            parts.append(f"The setting has touches of {first} and {second}.")
    if brand and (style := ", ".join(brand["details"]["style_words"][:6])):
        parts.append(f"Mood: {style}.")
    parts += [request and f"Also: {request}", NO_TEXT]
    return " ".join(part for part in parts if part)


def _items(brand: Record | None, products: Sequence[Record]) -> str:
    """One product from each category first, so that a scene shows what the store sells."""
    seen: set[str] = set()
    first: list[str] = []
    rest: list[str] = []
    for product in products:
        (rest if product["category"] in seen else first).append(product["name"])
        seen.add(product["category"])
    if names := (first + rest)[:SHOWN]:
        return ", ".join(names)
    if brand is None:
        return "simple everyday objects"
    text = re.sub(re.escape(brand["name"]), "this shop", brand["description"][:300], flags=re.I)
    return f"objects that suit this business: {text}"


def instruct(request: str) -> str:
    return f"{request} {KEEP} {NO_TEXT}"


def alt_text(kind: str, brand: Record | None, product: Record | None) -> str:
    """What the picture is, for people who cannot see it."""
    if product:
        return str(product["name"])
    name = brand["name"] if brand else "the store"
    return (
        f"{ {'brand': 'Mood picture', 'hero': 'Main picture', 'banner': 'Banner'}[kind] } of {name}"
    )
