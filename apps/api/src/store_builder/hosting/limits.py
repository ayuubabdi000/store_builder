"""What the owner of Store Builder must have decided before anything can be bought (FR-928)."""

from typing import Any

# In the order in which they are shown. There is no default for any of them.
NEEDED = ("share", "tax", "highest_price", "highest_month", "allowed", "most_places")
GRACE_DAYS = 14  # decision BD-EXP-001, until the owner chooses another number


def missing(limits: dict[str, Any]) -> list[str]:
    """The decisions that are not made. An empty list of sizes allows nothing."""
    return [name for name in NEEDED if limits.get(name) is None or limits[name] == []]


def grace_days(limits: dict[str, Any]) -> int:
    days = limits.get("grace_days")
    return GRACE_DAYS if days is None else int(days)
