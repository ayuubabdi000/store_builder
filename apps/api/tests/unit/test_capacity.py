"""How many stores a server takes, and which server gets the next one (010, FR-906)."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from store_builder.hosting.capacity import in_order, places_of

NOW = datetime(2027, 1, 1, tzinfo=UTC)
FINE = {"memory": 40, "disk": 40}


def server(name: str = "two", **changes: Any) -> dict[str, Any]:
    return {"_id": name, "state": "ready", "most": 6, "used": 2, "seen_at": NOW, **changes}


@pytest.mark.parametrize(
    ("memory", "most", "places"),
    [
        (8_192, 50, 6),  # KVM 2
        (4_096, 50, 2),
        (16_384, 50, 14),
        (16_384, 6, 6),  # never more than the owner allows
        (8_000, 50, 5),  # not a whole place more
        (2_048, 50, 0),
        (1_024, 50, 0),
    ],
)
def test_places_by_memory(memory: int, most: int, places: int) -> None:
    assert places_of(memory, most) == places


@pytest.mark.parametrize(
    "changes",
    [
        {"used": 6}, {"used": 7}, {"trouble": "disk"},
        {"seen_at": NOW - timedelta(minutes=5, seconds=1)}, {"seen_at": None},
        *({"state": one} for one in
          ("setting_up", "testing", "draining", "lost", "broken", "ended")),
    ],
)  # fmt: skip
def test_a_server_that_gets_nothing_new(changes: dict[str, Any]) -> None:
    assert in_order([server(**changes)], {"two": FINE}, NOW) == []


@pytest.mark.parametrize("name", ["memory", "disk"])
def test_above_80_percent(name: str) -> None:
    assert in_order([server()], {"two": {**FINE, name: 80}}, NOW) == ["two"]
    assert in_order([server()], {"two": {**FINE, name: 81}}, NOW) == []


def test_nothing_is_known_about_it() -> None:
    """Another server must have been looked at. The main one works as today."""
    unseen = server()
    assert in_order([unseen], {}, NOW) == []
    main = {"_id": "main", "state": "ready", "most": 6, "used": 0}
    assert in_order([main], {}, NOW) == ["main"]
    assert in_order([main], {"main": {**FINE, "disk": 95}}, NOW) == []


def test_the_main_server_first_and_then_the_fullest() -> None:
    """Few full servers cost less than many that are half empty."""
    servers = [server("a", used=1), server("b", used=5), server("main", used=0), server("c")]
    looks = dict.fromkeys(("a", "b", "c", "main"), FINE)
    assert in_order(servers, looks, NOW) == ["main", "b", "c", "a"]
