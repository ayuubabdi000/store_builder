"""Writes example answers without any AI, so the product can be tried before a model is connected.

It only rearranges the words of the brief. The website labels everything made with it.
"""

import json
from typing import Any

from store_builder.marketplace.catalog import exchange_rate
from store_builder.models_gateway.coding import ModelReply, ModelRequest

NAME = "stand_in"
STYLES = "src/styles/store.css"


# background, surface, text, primary, accent, font
LOOKS = (
    ("#ffffff", "#f3f6f4", "#17211c", "#1f6b4a", "#f2b84b", "DM Sans"),
    ("#fffaf3", "#ffffff", "#2b1d14", "#9a3b1b", "#f6c9a8", "Lora"),
    ("#ffffff", "#f2f4fb", "#1b1f3b", "#0b5fa5", "#ffd166", "Poppins"),
)


class StandInModel:
    name = NAME

    async def generate(self, request: ModelRequest) -> ModelReply:
        data = json.loads(request.messages[1]["content"])
        answer = _ANSWERS[data.get("task") or request.role](data)
        text = json.dumps(answer, ensure_ascii=False)
        size = sum(len(message["content"]) for message in request.messages)
        return ModelReply(text, size // 4, len(text) // 4)


def _business(data: dict[str, Any]) -> dict[str, Any]:
    brief, answers = data["brief"], data["answers"]
    # As the AI is told to: it asks only if nobody could know what is sold.
    if not answers and not brief["category"] and "something" in brief["description"].lower():
        return {"questions": ["What do you want to sell?"]}
    said = answers[0]["answer"] if answers else ""
    kind = (brief["category"] or said or "products")[:40]
    # The same example prices in any currency, so that found products still fit them.
    rate = exchange_rate("USD", brief["currency"]) or 1
    place = brief["country"]
    assumptions = [
        "This is an example plan. No AI has read your brief yet.",
        "Prices are placeholders, not advice.",
    ]
    if data["change_request"]:
        assumptions.append("You asked for a change, which the example plan cannot make.")
    return {
        "name": brief["business_name"] or "Example Store",
        "customers": brief["target_customers"] or "People who like good things",
        "market": place[:200],
        "language": "English",
        "positioning": brief["description"][:300],
        "style": brief["style"] or "Clean and simple",
        "delivery_area": place[:200],
        "quantity_limit": None,
        "categories": [
            {
                "name": f"Popular {kind}",
                "count": 4,
                "price_low": round(10 * rate),
                "price_high": round(40 * rate),
                "features": ["Suits everyday use"],
                "search_terms": [kind],
            },
            {
                "name": f"{kind} gifts",
                "count": 3,
                "price_low": round(15 * rate),
                "price_high": round(60 * rate),
                "features": ["Ready to give"],
                "search_terms": [f"{kind} gift"],
            },
        ],
        "assumptions": assumptions,
        "unsupported": [],
        "questions": [],
    }


def _words(data: dict[str, Any]) -> dict[str, Any]:
    words = " ".join(data["change_request"].split()[:5])[:60]
    return {"searches": [{"category": c["name"], "words": words} for c in data["categories"]]}


def _pick(data: dict[str, Any]) -> dict[str, Any]:
    return {"picks": [result["id"] for result in data["results"]][: data["most"]]}


def _write(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "products": [
            {
                "id": item["id"],
                "name": item["title"][:120],
                "description": f"{item['title']}. This is an example text.",
                "translations": {},
            }
            for item in data["listings"]
        ]
    }


def _samples(data: dict[str, Any]) -> dict[str, Any]:
    first = len(data["existing"]) + 1
    return {
        "products": [
            {
                "name": f"Sample {number}: {data['category']}",
                "description": "An example product. Replace it with one of your own.",
                "price": data["price_low"],
            }
            for number in range(first, first + data["count"])
        ]
    }


def _review(data: dict[str, Any]) -> dict[str, Any]:
    return {"unsuitable": []}


def _brand(data: dict[str, Any]) -> dict[str, Any]:
    business, previous = data["business"], data["previous"]
    used = previous["look"]["colors"]["primary"] if previous else None
    looks = [look[3] for look in LOOKS]
    # The next look in the list, so that asking for another brand shows a difference.
    look = LOOKS[(looks.index(used) + 1) % len(LOOKS) if used in looks else 0]
    reason = "This is an example. No AI has thought about your customers yet."
    if data["change_request"]:
        reason += " You asked for a change, which the example can only answer with other colors."
    return {
        "name": business["given_name"] or "Example Store",
        "tagline": "Made for people like you",
        "description": business["positioning"],
        "voice": {
            "tone": "Friendly and clear, in short sentences",
            "use": ["simple", "welcome"],
            "avoid": ["cheap", "hurry"],
        },
        "look": {
            "colors": dict(
                zip(("background", "surface", "text", "primary", "accent"), look[:5], strict=True)
            ),
            "font": look[5],
            "style_words": ["simple", "friendly"],
        },
        "reason": reason,
    }


def _arrange(data: dict[str, Any]) -> dict[str, Any]:
    brand, products = data["brand"], data["products"]
    categories = list(dict.fromkeys(product["category"] for product in products))
    collections = [{"name": name, "category": name} for name in categories[:11]]
    if rest := [p["id"] for p in products if p["category"] in categories[11:]]:
        collections.append({"name": "More", "products": rest})
    # One from each category first, so that the home page shows the whole range.
    first = {product["category"]: product["id"] for product in reversed(products)}
    order = sorted((product["id"] for product in products), key=lambda i: i not in first.values())
    blocks = {
        "hero": {"heading": brand["tagline"][:80], "text": brand["description"][:300]},
        "featured": {"heading": "Featured", "products": order[:4]},
        "collections": {"heading": "Shop by category"},
        "banner": {"heading": brand["name"]},
        "about": {"heading": "Our story", "text": brand["description"][:300]},
    }
    return {
        "collections": collections,
        "menu": [
            {"label": "Shop all", "goes_to": "products"},
            *({"label": c["name"][:30], "goes_to": c["name"]} for c in collections[:4]),
            {"label": "About", "goes_to": "about"},
        ],
        "home": [{"type": name, **blocks[name]} for name in data["sections"]],
        "filters": data["filters"][:6],
        "sort": "featured",
        "about": {"heading": "Our story", "text": brand["description"]},
        "footer": brand["tagline"],
    }


def _design(data: dict[str, Any]) -> dict[str, Any]:
    request = data["request"].casefold()
    if any(word in request for word in ("password", "database", "payment", "test store")):
        return {"refusal": "A design cannot change that. It only changes how your store looks."}
    if "surprise" in request and "answer" not in data:
        return {"question": "Do you want it calm or bold?"}
    return {
        "style": {"corners": "Example corners"},
        "sections": [{"name": "all", "phone": "As before", "computer": "As before"}],
        "files": [STYLES],
        "checks": [f"The corners fit {data['brand']['colors']['primary']}"],
    }


def _code(data: dict[str, Any]) -> dict[str, Any]:
    request, styles = data["request"].casefold(), data["files"][STYLES]
    if "break" in request:  # shows what happens when the checks fail
        broken = 'export const broken: number = "text";\n'
        return {"files": {"src/components/Broken.ts": broken}, "summary": "A broken example."}
    if "package" in request:  # shows that a protected file stays as it is
        return {"files": {"package.json": "{}"}, "summary": "A forbidden example."}
    # The new store's design depends on its style words, so that two stores can look different.
    words = " ".join(data["design"]["checks"]) + request
    corner = 0 if "square" in request else 8 + sum(map(ord, words)) % 25
    look = f"\n.button,\n.picture,\n.hero img {{\n  border-radius: {corner}px;\n}}\n"
    return {
        "files": {STYLES: styles + look},
        "summary": "An example change: buttons and pictures have other corners. No AI made this.",
        "unmet_checks": [],
    }


_ANSWERS = {
    "design": _design,
    "code": _code,
    "store_builder": _arrange,
    "business": _business,
    "brand": _brand,
    "words": _words,
    "pick": _pick,
    "write": _write,
    "samples": _samples,
    "review": _review,
}
