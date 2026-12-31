"""Finds database rules that the version before could not live with (006, FR-531).

After going back, the older program still writes to the newer database. So a new migration may only
allow more than before, and never less.
"""

from collections.abc import Mapping
from typing import Any

LOWEST = ("minimum", "minLength", "minItems", "minProperties")
HIGHEST = ("maximum", "maxLength", "maxItems", "maxProperties")
KNOWN = {
    *LOWEST, *HIGHEST,
    "bsonType", "enum", "pattern", "required", "properties", "additionalProperties", "items",
    "anyOf",
}  # fmt: skip


def _list(value: Any) -> set[Any]:
    return set(value) if isinstance(value, list) else {value}


def narrower(old: Mapping[str, Any], new: Mapping[str, Any], at: str = "") -> list[str]:
    """What `old` allowed and `new` refuses. Empty if the older program can go on."""
    where, found = at or "the record", []
    if strange := (old.keys() | new.keys()) - KNOWN:
        if any(old.get(name) != new.get(name) for name in strange):
            found.append(f"{where}: look yourself at {', '.join(sorted(strange))}")
    for word, says in (("bsonType", "another type"), ("enum", "a value is not allowed any more")):
        if word in new and (word not in old or _list(old[word]) - _list(new[word])):
            found.append(f"{where}: {says}")
    if "anyOf" in new and not all(one in new["anyOf"] for one in old.get("anyOf") or [None]):
        found.append(f"{where}: look yourself at anyOf")  # one more way is fine
    if "pattern" in new and new["pattern"] != old.get("pattern"):
        found.append(f"{where}: another pattern")
    for name in LOWEST:
        if name in new and new[name] > old.get(name, float("-inf")):
            found.append(f"{where}: {name} is higher")
    for name in HIGHEST:
        if name in new and new[name] < old.get(name, float("inf")):
            found.append(f"{where}: {name} is lower")
    if added := set(new.get("required", [])) - set(old.get("required", [])):
        found.append(f"{where}: now needs {', '.join(sorted(added))}")
    before, after = old.get("properties", {}), new.get("properties", {})
    closed = new.get("additionalProperties") is False
    if closed and old.get("additionalProperties") is not False:
        found.append(f"{where}: other fields are refused now")
    for name, rule in before.items():
        if name in after:
            found += narrower(rule, after[name], f"{at}.{name}" if at else name)
        elif closed:
            found.append(f"{where}: {name} is gone")
    if "items" in new:
        found += narrower(old.get("items", {}), new["items"], f"{where}[]")
    return found
