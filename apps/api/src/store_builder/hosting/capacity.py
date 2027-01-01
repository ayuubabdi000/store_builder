"""How many stores fit on a server, and which server gets the next one (010, FR-906).

A store with reserved power runs several copies of itself, and takes a place for each (015, R5).
This only decides. PlaceData in core/database.py keeps the places, all or nothing.
"""

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any

MAIN = "main"  # the server that Store Builder itself runs on
GB = 1024
APART = 2 * GB  # one for the system, and one for a new version that is tested beside the old one
EACH = GB  # what a store may use at most
FULL = 80  # percent of memory or disk. Above it, nothing new comes.
SEEN = timedelta(minutes=5)  # an older look says nothing about now
MOST_PLACES = 50  # on one server, while the operator has not set a limit
KEPT = timedelta(minutes=30)  # so long a place waits for a store that does not start
MOVING = timedelta(minutes=10)  # so long a store may take to start on another server
MOST_COPIES = 8  # of one store


def places_of(memory_mb: int, most: int) -> int:
    """`most` is what the owner allows for one server."""
    return max(0, min(most, (memory_mb - APART) // EACH))


def takes_new(
    server: Mapping[str, Any],
    look: Mapping[str, Any] | None,
    now: datetime,
    size: int = 1,
    store: Any = None,
) -> bool:
    if (
        server["state"] != "ready"
        or server.get("trouble")
        or server["used"] + size > server["most"]
    ):
        return False
    if server.get("only_for", store) != store:
        return False  # nobody else ever comes here
    if look and max(look["memory"], look["disk"]) > FULL:
        return False
    if server["_id"] == MAIN:
        return True  # it is the one that asks, so it is there
    seen_at = server.get("seen_at")
    return look is not None and seen_at is not None and now - seen_at <= SEEN


def in_order(
    servers: Iterable[Mapping[str, Any]],
    looks: Mapping[Any, Mapping[str, Any]],
    now: datetime,
    size: int = 1,
    store: Any = None,
) -> list[Any]:
    """The servers that can take this store: its own, the main one, and then the fullest.

    Few full servers cost less than many that are half empty.
    """
    free = [one for one in servers if takes_new(one, looks.get(one["_id"]), now, size, store)]
    free.sort(
        key=lambda one: (
            "only_for" not in one,
            one["_id"] != MAIN,
            one["most"] - one["used"],
            str(one["_id"]),
        )
    )
    return [one["_id"] for one in free]


def reserved_in(plan: Mapping[str, Any], now: datetime) -> int:
    """How many stores get reserved power. An earlier plan counts until its own end."""
    before = plan.get("before") or {}
    earlier = before.get("reserved", 0) if before and before["until"] > now else 0
    return max(int(plan.get("reserved", 0)), int(earlier))


def leaves_enough(
    spare: Mapping[Any, int], name: Any, size: int, block: int, sold: int, *, due: bool = False
) -> bool:
    """Whether what was sold still fits after a store of this size came to the server `name`.

    `spare` is how much each server has left. Every reserved store needs `block` places on one
    server. What is too little already must at least not get less. A store that was sold one itself
    (`due`) may take it, or the last ones would be kept for everybody and given to nobody.
    """
    before = sum(one // block for one in spare.values())
    return before - spare[name] // block + (spare[name] - size) // block >= min(sold, before - due)
