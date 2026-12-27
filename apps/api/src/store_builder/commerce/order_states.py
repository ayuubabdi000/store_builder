"""Test orders: new, done, or canceled (003, FR-201 to FR-203). Real ones have steps."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from store_builder.commerce.stock import returning
from store_builder.core.database import Change, ConditionFailed, Insert, Record, StoreData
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


def changed() -> AppError:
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
    if not order["is_test"]:
        raise AppError(
            409,
            "use_steps",
            "This is a real order.",
            "Open it, and choose its next step.",
            work_saved=True,
        )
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
        raise changed()
    if (now, to) == ("done", "canceled"):
        raise AppError(
            409,
            "cannot_cancel",
            "Only a new order can be canceled.",
            "Put this order back to new first.",
            work_saved=True,
        )
    if (now, to) not in ALLOWED:
        raise changed()
    same = {"revision": {"$in": [1, None]} if seen == 1 else seen}
    fields = {"state": to, "revision": seen + 1, "state_changed_at": datetime.now(UTC)}
    event = new_event("order.changed", user_id=user_id, number=number, before=now, after=to)
    try:
        # A canceled order gives its pieces back in the same moment, and only once.
        await store.save_together(
            Change(
                "orders",
                {"number": number, **same, **in_state(now)},
                {"$set": fields},
                required=True,
            ),
            *(returning(order.get("stock_taken", [])) if to == "canceled" else []),
            Insert("events", [event]),
        )
    except ConditionFailed:
        raise changed() from None  # another window was a moment faster
    return {**order, **fields}
