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
SHOWN = 3  # products in one scene, so that each one is drawn right
# The same for every product, so that a store looks like one store.
SETTING = (
    "Centered on a seamless plain off-white background, in soft daylight from the left with one"
    " soft shadow. The whole product is in view, in its true colors and in sharp focus."
)
SCENES = {
    "brand": "A calm still life photo, in soft natural light, with these products in the middle:"
    " {items}",
    "hero": "A bright lifestyle photo at home, in soft natural daylight, with these products close"
    " together in the middle of a table, with free space around them: {items}",
    "banner": "A wide and bright photo, in soft natural daylight, with these products in one row in"
    " the middle of a table, with free space at both ends: {items}",
}
# Facts that a camera can see. Others make the model draw something else.
VISIBLE = re.compile(
    r"\b(materials?|fabric|shape|colou?r|style|pattern|fit|neck\w*|sleeves?|collar|finish|texture|"
    r"surface|length|closure|craft|design|type)\b",
    re.IGNORECASE,
)
# Sentences about a choice, a use, or time, which cannot be seen.
UNSEEN = re.compile(
    r"\b(available|colou?rs|sizes|scents|fragrances|suit\w*|intended|ideal|perfect|burns?|burning|"
    r"hours?|supplied|shipping|smells?)\b",
    re.IGNORECASE,
)
_SIDES = re.compile(r"\d+(?:\.\d+)?(?:\s*(?:x|\*|\u00d7|by)\s*\d+(?:\.\d+)?)+", re.IGNORECASE)
THIN = 5  # how many times longer than wide something is before the model must be told
_NUMBERS = dict(
    zip(
        "two three four five six seven eight nine ten twelve".split(),
        (2, 3, 4, 5, 6, 7, 8, 9, 10, 12),
        strict=True,
    )
)
_COUNT = rf"(\d{{1,4}}|{'|'.join(_NUMBERS)})"
_SET = re.compile(
    rf"\b(?:(?:set|pack|box) of {_COUNT}|{_COUNT}[ -]?(?:pieces?|packs?|pcs))\b", re.IGNORECASE
)
COUNTABLE = 12  # more pieces than this cannot be drawn exactly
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


def looks_like(product: Record) -> str:
    """What a camera would see of this product, from its saved facts only."""
    name = product["name"]
    sentences = re.split(r"(?<=[.!?])\s+", product.get("description", ""))
    seen = [one for one in sentences if one and not UNSEEN.search(one)][:2]
    options = {o["name"].casefold(): o["values"] for o in product.get("options", []) if o["values"]}
    color = next((values[0] for key, values in options.items() if re.search("colou?r", key)), None)
    facts = [
        f"{fact['name']}: {fact['value']}"
        for fact in product.get("attributes", [])
        if VISIBLE.search(fact["name"]) and not (color and "colo" in fact["name"].casefold())
    ][:5]
    if color:
        facts.append(f"Color: {color}")
    # What decides the shape comes first, because the model follows the beginning best.
    parts = [f"{name}.", _pieces(name), _proportions(product, options), *seen]
    parts.append(f"{', '.join(facts)}." if facts else "")
    return " ".join(part for part in parts if part)[:600]


def _proportions(product: Record, options: dict[str, list[str]]) -> str:
    size = next((values[0] for key, values in options.items() if "size" in key), "")
    found = _SIDES.search(size) or _SIDES.search(product.get("description", ""))
    sides = sorted(map(float, re.findall(r"\d+(?:\.\d+)?", found[0]))) if found else []
    # Compared with the second longest side, because a flat blanket is thin but not slender.
    if not sides or sides[0] == 0 or (times := sides[-1] / sides[-2]) < THIN:
        return ""
    return f"Very slender and thin, about {times:.0f} times as long as it is wide."


def _pieces(name: str) -> str:
    found = _SET.search(name)
    if not found:
        return ""
    word = (found[1] or found[2]).casefold()
    count = _NUMBERS.get(word) or int(word)
    if count > COUNTABLE:
        return "Show many pieces together."
    if count < 2:
        return ""
    # The model loses count in a long row, but not in short ones.
    rows = next((rows for rows in (2, 3) if count > 4 and count % rows == 0), 1)
    order = f"in {rows} rows of {count // rows}" if rows > 1 else "side by side"
    return f"Exactly {count} pieces, {order}."


def describe(kind: str, brand: Record | None, products: Sequence[Record], request: str) -> str:
    """`products` is the one to show, or for the store's own pictures, the products it sells."""
    if kind == "product":
        parts = [f"Studio product photo. {looks_like(products[0])}", request or SETTING]
        return " ".join([*parts, NO_TEXT])
    parts = [SCENES[kind].format(items=_items(brand, products))]
    if brand:
        colors = brand["colors"]
        first, second = color_word(colors["primary"]), color_word(colors["accent"])
        parts.append(f"The setting has small touches of {first} and {second}.")
        if style := ", ".join(brand["details"]["style_words"][:6]):
            parts.append(f"Mood: {style}.")
    parts += [f"Also: {request}" if request else "", NO_TEXT]
    return " ".join(part for part in parts if part)


def _items(brand: Record | None, products: Sequence[Record]) -> str:
    """One product from each category first, so that a scene shows what the store sells."""
    seen: set[str] = set()
    first: list[str] = []
    rest: list[str] = []
    for product in products:
        (rest if product["category"] in seen else first).append(looks_like(product))
        seen.add(product["category"])
    if shown := (first + rest)[:SHOWN]:
        return " ".join(f"({number}) {one}" for number, one in enumerate(shown, start=1))
    if brand is None:
        return "simple everyday objects."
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
