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
