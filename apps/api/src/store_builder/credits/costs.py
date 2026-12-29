"""What finished work really cost the operator (008, FR-713). Whole millionths of a dollar."""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from store_builder.credits.prices import FIRST, price_of

MILLION = 1_000_000
CREDIT = 10_000  # what one credit is sold for: a cent


def cost_of(use: Mapping[str, int], provider: Mapping[str, Any]) -> int:
    """Rounded only once, at the end, to the nearest millionth of a dollar."""
    texts = use["input"] * provider["input"] + use["output"] * provider["output"]
    others = use["searches"] * provider["search"] + use["pictures"] * provider["picture"]
    return int((texts + MILLION // 2) // MILLION + others)


def entry_of(job: Mapping[str, Any], ended_at: datetime) -> dict[str, Any]:
    """What a finished job used, and what it would bring in. Without its account and its store."""
    used = job.get("usage", {})
    return {
        "_id": job["_id"],
        "month": f"{ended_at:%Y-%m}",
        "kind": job["kind"],
        "ended": job["status"],
        "credits": _brings(job),
        "input": used.get("input_tokens", 0),
        "output": used.get("output_tokens", 0),
        "searches": used.get("searches", 0),
        "pictures": used.get("images", 0),
    }


def _brings(job: Mapping[str, Any]) -> int:
    """Nobody pays for failed work, for cancelled work that asked no AI, or for the operator's.

    The few failures that count after the first ten of a month are left out, until credits are
    really held (T764).
    """
    used, reserved = job.get("usage", {}), job.get("reserved")
    if reserved is None or job["status"] == "failed" or job["kind"] not in FIRST:
        return 0
    if job["status"] == "cancelled" and not (used.get("calls") or used.get("images")):
        return 0
    return price_of(job["kind"], reserved["pictures"])
