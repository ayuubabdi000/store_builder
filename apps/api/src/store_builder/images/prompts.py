"""Turns brand and product data into a picture description. Code writes it, not an agent."""

from store_builder.core.database import Record

NO_TEXT = "No text, no letters, no labels, no logos, no watermarks, and no people's faces."
KEEP = "Change only what is asked. Keep everything else in the picture the same."
SUBJECTS = {
    "brand": "A mood picture that shows the feeling of an online store. A calm still life.",
    "hero": "A wide main picture for the top of an online store's home page. Empty space on the"
    " left side.",
    "banner": "A wide and low banner picture for an online store. Simple, with empty space.",
}


def describe(kind: str, brand: Record | None, product: Record | None, request: str) -> str:
    parts = []
    if kind == "product" and product:
        facts = ", ".join(f"{a['name']}: {a['value']}" for a in product["attributes"][:6])
        parts += [
            f"A clean product photo of one {product['name']}, on a plain light background.",
            f"Category: {product['category']}.",
            product["description"][:300],
            facts and f"Details: {facts}.",
        ]
    else:
        parts.append(SUBJECTS[kind])
    if brand:
        style = ", ".join(brand["details"]["style_words"][:6])
        if kind != "product":
            colors = brand["colors"]
            parts += [
                f"The store: {brand['description'][:300]}",
                f"Colors: {colors['background']}, {colors['primary']}, and {colors['accent']}.",
            ]
        parts.append(style and f"Style: {style}.")
    parts += [request and f"The owner asks for: {request}", NO_TEXT]
    return " ".join(part for part in parts if part)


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
