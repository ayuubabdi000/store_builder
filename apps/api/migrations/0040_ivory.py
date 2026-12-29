"""Takes the color ivory out of the rule about protected animals (006, FR-502).

The rules are in the database, and the operator can change them. So this changes the words only if
they are still the first ones, and leaves everything that somebody has chosen.
"""

from datetime import UTC, datetime
from typing import Any

from store_builder.core.database import Database
from store_builder.trust.rules import FIRST

NEW = next(one for one in FIRST if one["name"]["en"] == "Protected animals")
RULE = NEW["_id"]
BEFORE: dict[str, Any] = {
    "unclear": ["ivory", "cheetah", "cheetahs", "exotic animals", "wild animals", "haramcad"],
    "except": [
        "ivory white", "ivory color", "ivory colour", "ivory candle", "ivory candles",
        "cheetah print",
    ],
}  # fmt: skip


async def up(database: Database) -> None:
    words = {name: NEW[name] for name in ("unclear", "except")}
    await database["rules"].update_one(
        {"_id": RULE, **BEFORE},
        {"$set": {**words, "changed_at": datetime.now(UTC)}, "$inc": {"revision": 1}},
    )
