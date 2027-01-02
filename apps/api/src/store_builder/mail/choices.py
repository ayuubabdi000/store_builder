"""Which emails somebody wants from a store (013, FR-1225). It only decides."""

from collections.abc import Mapping
from typing import Any

from store_builder.mail.kinds import Choice

# For whoever has not chosen yet.
AT_FIRST: dict[Choice, bool] = {"orders": True, "stock": True, "week": False}


def wants(chosen: Mapping[str, Any] | None, what: Choice) -> bool:
    return bool(chosen[what]) if chosen else AT_FIRST[what]
