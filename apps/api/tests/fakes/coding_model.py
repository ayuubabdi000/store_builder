"""A model that gives prepared replies: good, broken, or hostile."""

import asyncio
import json
from typing import Any

from store_builder.models_gateway.coding import ModelReply, ModelRequest

QUESTIONS = {"questions": ["Men, women, or both?", "How many of each at most?"]}
PLAN: dict[str, Any] = {
    "customers": "People who like natural homes",
    "market": "Kenya",
    "language": "English",
    "positioning": "Local beeswax, poured by hand",
    "style": "calm and natural",
    "delivery_area": "Nairobi",
    "quantity_limit": 20,
    "categories": [
        {
            "name": "Candles",
            "count": 6,
            "price_low": 8,
            "price_high": 40.5,
            "features": ["beeswax"],
            "search_terms": ["beeswax candle"],
        }
    ],
    "assumptions": ["English text"],
    "unsupported": [],
    "questions": [],
}

BRAND: dict[str, Any] = {
    "name": "Golden Hive",
    "tagline": "Light from the hive",
    "description": "Beeswax candles, poured by hand in Nairobi.",
    "voice": {"tone": "warm and calm", "use": ["glow"], "avoid": ["cheap"]},
    "look": {
        "colors": {
            "background": "#FFFFFF",
            "surface": "#fff8e7",
            "text": "#2b1d14",
            "primary": "#7a4a00",
            "accent": "#f2b84b",
        },
        "font": "Lora",
        "style_words": ["natural"],
    },
    "reason": "Calm colors suit people who like natural homes.",
}


def look(font: str = "Lora", **colors: str) -> dict[str, Any]:
    """The brand's look with other colors or another font."""
    old = BRAND["look"]
    return {**old, "font": font, "colors": {**old["colors"], **colors}}


def plan(**changes: Any) -> dict[str, Any]:
    return {**PLAN, **changes}


def category(**changes: Any) -> list[dict[str, Any]]:
    return [{**PLAN["categories"][0], **changes}]


class FakeModel:
    name = "fake"

    def __init__(self, *replies: Any) -> None:
        """Each reply is a dict, raw text, or an error to raise. The last one is repeated."""
        self.replies = list(replies)
        self.requests: list[ModelRequest] = []
        self.may_reply = asyncio.Event()
        self.may_reply.set()

    async def generate(self, request: ModelRequest) -> ModelReply:
        self.requests.append(request)
        await self.may_reply.wait()
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return ModelReply(reply if isinstance(reply, str) else json.dumps(reply), 700, 300)

    def data(self, index: int = -1) -> dict[str, Any]:
        return json.loads(self.requests[index].messages[1]["content"])
