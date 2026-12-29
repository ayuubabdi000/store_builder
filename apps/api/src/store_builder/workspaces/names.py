"""Who did what in a store (006, FR-524)."""

from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

from store_builder.agents.schemas import Strict
from store_builder.core.database import Record, StoreData

FORMER = "a helper from before"


class Names:
    def __init__(self, known: Mapping[UUID, str], several: bool) -> None:
        self._known, self._several = known, several

    def of(self, user_id: UUID | None) -> str | None:
        """Nothing in a store where nobody has ever helped, because it is always the owner."""
        if user_id is None or not self._several:
            return None
        return self._known.get(user_id, FORMER)


async def names_of(store: StoreData) -> Names:
    """How the people who work in this store are called, for whoever looks now."""
    if store.people is None:
        return Names({}, several=False)
    owner_id, reader_id = store.people
    query = {"user_id": {"$exists": True}}
    helpers = await store.find("helpers", query, limit=1000)
    known = {one["user_id"]: one.get("email", FORMER) for one in helpers}
    return Names({**known, owner_id: "the owner", reader_id: "you"}, several=bool(helpers))


class ChangedBy(Strict):
    who: str
    at: datetime


def changed_by(record: Record, names: Names) -> ChangedBy | None:
    found = record.get("changed")
    who = names.of(found["user_id"]) if found else None
    return ChangedBy(who=who, at=found["at"]) if found and who else None
