"""How many stores fit on a server, and which server gets the next one (010, FR-906).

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


def places_of(memory_mb: int, most: int) -> int:
    """`most` is what the owner allows for one server."""
    return max(0, min(most, (memory_mb - APART) // EACH))


def takes_new(server: Mapping[str, Any], look: Mapping[str, Any] | None, now: datetime) -> bool:
    if server["state"] != "ready" or server.get("trouble") or server["used"] >= server["most"]:
        return False
    if look and max(look["memory"], look["disk"]) > FULL:
        return False
    if server["_id"] == MAIN:
        return True  # it is the one that asks, so it is there
    seen_at = server.get("seen_at")
    return look is not None and seen_at is not None and now - seen_at <= SEEN


def in_order(
    servers: Iterable[Mapping[str, Any]], looks: Mapping[Any, Mapping[str, Any]], now: datetime
) -> list[Any]:
    """The servers that can take one more store: the main one, and then the fullest.

    Few full servers cost less than many that are half empty.
    """
    free = [one for one in servers if takes_new(one, looks.get(one["_id"]), now)]
    free.sort(key=lambda one: (one["_id"] != MAIN, one["most"] - one["used"], str(one["_id"])))
    return [one["_id"] for one in free]
