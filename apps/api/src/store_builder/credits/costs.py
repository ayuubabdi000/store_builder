"""What finished work really cost the operator (008, FR-713). Whole millionths of a dollar."""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from store_builder.credits.prices import EACH_FIVE, FIRST, price_of

MILLION = 1_000_000
CREDIT = 10_000  # what one credit is sold for: a cent


MOST_PERCENT = 30  # of what the credits bring in. Above it, the operator is warned (FR-713).


def percent_of(cost: int, brings: int) -> int | None:
    """Whole percent, rounded down. None if nothing was brought in."""
    return cost * 100 // brings if brings else None


def is_dear(cost: int, brings: int) -> bool:
    return bool(brings) and cost * 100 > brings * MOST_PERCENT


def cost_of(use: Mapping[str, int], provider: Mapping[str, Any]) -> int:
    """Rounded only once, at the end, to the nearest millionth of a dollar."""
    texts = use["input"] * provider["input"] + use["output"] * provider["output"]
    others = use["searches"] * provider["search"] + use["pictures"] * provider["picture"]
    return int((texts + MILLION // 2) // MILLION + others)


def entry_of(
    job: Mapping[str, Any], ended_at: datetime, prices: dict[str, int] = FIRST
) -> dict[str, Any]:
    """What a finished job used, and what it would bring in. Without its account and its store."""
    used = job.get("usage", {})
    return {
        "_id": job["_id"],
        "month": f"{ended_at:%Y-%m}",
        "kind": job["kind"],
        "ended": job["status"],
        "credits": _brings(job, prices),
        "input": used.get("input_tokens", 0),
        "output": used.get("output_tokens", 0),
        "searches": used.get("searches", 0),
        "pictures": used.get("images", 0),
        "agents": [{"agent": name, **used["agents"][name]} for name in sorted(used["agents"])]
        if "agents" in used
        else [],
    }


def _brings(job: Mapping[str, Any], prices: dict[str, int]) -> int:
    """Nobody pays for failed work, for cancelled work that asked no AI, or for the operator's.

    Before credits begin, this is what the work would bring in. Afterwards the job knows what was
    really charged.
    """
    used, reserved = job.get("usage", {}), job.get("reserved")
    if reserved is None or job["status"] == "failed" or job["kind"] not in FIRST:
        return 0
    if job["status"] == "cancelled" and not any(
        used.get(name) for name in ("calls", "searches", "images")
    ):
        return 0
    if job["kind"] in EACH_FIVE:
        return price_of(job["kind"], used.get("photos", 0), prices)
    return price_of(job["kind"], reserved["pictures"], prices)
