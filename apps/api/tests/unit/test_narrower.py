"""The check that keeps going back to the version before possible (006, FR-531)."""

from copy import deepcopy
from typing import Any

import pytest

from tests.narrower import narrower

OLD: dict[str, Any] = {
    "bsonType": "object",
    "required": ["_id"],
    "properties": {
        "_id": {"bsonType": "binData"},
        "state": {"enum": ["a", "b"]},
        "text": {"bsonType": "string", "minLength": 1, "maxLength": 10},
        "list": {"bsonType": "array", "maxItems": 4, "items": {"enum": ["x"]}},
    },
    "additionalProperties": False,
}


def change(path: str, value: Any) -> dict[str, Any]:
    new = deepcopy(OLD)
    *way, last = path.split(".")
    place = new
    for part in way:
        place = place[part]
    if value is None:
        del place[last]
    else:
        place[last] = value
    return new


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("properties.more", {"bsonType": "int"}),
        ("properties.state.enum", ["a", "b", "c"]),
        ("properties.text.maxLength", 20),
        ("properties.text.minLength", 0),
        ("properties.text.bsonType", ["string", "null"]),
        ("properties.list.maxItems", 5),
        ("properties.list.items.enum", ["x", "y"]),
        ("required", []),
    ],
)
def test_allowing_more_is_fine(path: str, value: Any) -> None:
    assert narrower(OLD, OLD) == [] == narrower(OLD, change(path, value))


def test_one_more_way_is_fine() -> None:
    old = {**OLD, "anyOf": [{"required": ["text"]}]}
    assert narrower(old, {**old, "anyOf": [*old["anyOf"], {"required": ["list"]}]}) == []
    assert narrower(old, OLD) == []
    [found] = narrower(old, {**old, "anyOf": [{"required": ["list"]}]})
    assert "look yourself" in found


@pytest.mark.parametrize(
    ("path", "value", "says"),
    [
        ("required", ["_id", "text"], "now needs text"),
        ("properties.state", None, "state is gone"),
        ("properties.state.enum", ["a"], "a value is not allowed any more"),
        ("properties.text.maxLength", 5, "maxLength is lower"),
        ("properties.text.minLength", 2, "minLength is higher"),
        ("properties.text.pattern", "^a", "another pattern"),
        ("properties.text.bsonType", "int", "another type"),
        ("properties.list.items.enum", ["y"], "a value is not allowed any more"),
        ("anyOf", [], "look yourself"),
    ],
)
def test_allowing_less_is_found(path: str, value: Any, says: str) -> None:
    [found] = narrower(OLD, change(path, value))
    assert says in found
