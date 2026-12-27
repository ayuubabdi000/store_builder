"""New, done, or canceled (FR-201 to FR-203). Nothing else of an order can be changed (FR-207)."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event

State = Literal["new", "done", "canceled"]
ALLOWED = {("new", "done"), ("done", "new"), ("new", "canceled")}


def state_of(order: Record) -> State:
    """Orders from before there were states count as new."""
    state: State = order.get("state", "new")
    return state


def revision_of(order: Record) -> int:
    return int(order.get("revision", 1))


def in_state(state: State) -> Record:
    # None also finds orders that do not have the field.
    return {"state": {"$in": ["new", None]} if state == "new" else state}


def _changed() -> AppError:
    return AppError(
        409,
        "order_changed",
        "This order was changed in the meantime.",
        "Look at it again, then decide.",
        work_saved=True,
    )


async def change_state(
    store: StoreData, number: int, to: State, seen: int, user_id: UUID
) -> Record:
    """`seen` is the revision that the owner looked at while deciding."""
    order = await store.find_one("orders", {"number": number})
    if order is None:
        raise not_found()
    now = state_of(order)
    if now == "canceled":
        raise AppError(
            409,
            "order_canceled",
            "This order is canceled, and stays canceled.",
            "The shopper can place a new order.",
            work_saved=True,
        )
    if seen != revision_of(order):
        raise _changed()
    if (now, to) == ("done", "canceled"):
        raise AppError(
            409,
            "cannot_cancel",
            "Only a new order can be canceled.",
            "Put this order back to new first.",
            work_saved=True,
        )
    if (now, to) not in ALLOWED:
        raise _changed()
    same = {"revision": {"$in": [1, None]} if seen == 1 else seen}
    changed = await store.update_one(
        "orders",
        {"number": number, **same, **in_state(now)},
        {"$set": {"state": to, "revision": seen + 1, "state_changed_at": datetime.now(UTC)}},
        event=new_event("order.changed", user_id=user_id, number=number, before=now, after=to),
    )
    if changed is None:
        raise _changed()  # another window was a moment faster
    return changed
