"""The steps of a real order (005, FR-414 to FR-418, and "Steps" in data-model.md).

Nobody but the owner can say that money arrived. Every step is kept, and none is ever changed.
"""

import re
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BeforeValidator, Field

from store_builder.agents.schemas import Strict
from store_builder.commerce.codes import giving_back, using_again
from store_builder.commerce.order_states import changed, revision_of
from store_builder.commerce.orders import DETAILS_LAST, OPEN_LASTS, TRIES
from store_builder.commerce.receipts import money_back, receipt_of
from store_builder.commerce.selling import ways
from store_builder.commerce.stock import returning, taking
from store_builder.core.database import (
    Change,
    ConditionFailed,
    Insert,
    Numbered,
    Record,
    Remove,
    StoreData,
    Tell,
)
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.workspaces.text import clean_line

Step = Literal["to_pay", "to_check", "to_deliver", "on_the_way", "ready", "delivered", "canceled"]
ENDED = ("delivered", "canceled")
UNPAID = ("to_pay", "to_check")
UNDER_WAY = ("to_deliver", "on_the_way", "ready")
REFERENCE = re.compile(r"[A-Z0-9-]{4,40}")
# An order holds 50 steps. The last ones are kept free, so that it can always come to its end.
MOST_OF_SHOPPER = 20
MOST_BEFORE_THE_END = 40


class NextStep(Strict):
    to: Step
    revision: int = Field(ge=1, le=1_000_000)
    arrived_minor: int | None = Field(default=None, ge=1, le=100_000_000)  # if another sum came
    paid: bool | None = None  # for cash: whether the owner got it
    note: Annotated[str, BeforeValidator(lambda v: clean_line(v) if isinstance(v, str) else v)] = (
        Field(default="", max_length=200)
    )  # the shopper reads it


class Returned(Strict):
    revision: int = Field(ge=1, le=1_000_000)
    note: Annotated[str, BeforeValidator(lambda v: clean_line(v) if isinstance(v, str) else v)] = (
        Field(min_length=3, max_length=200)
    )
    # Only for an order that ended by itself: how much came late, and went back at once.
    arrived_minor: int | None = Field(default=None, ge=1, le=100_000_000)


def is_paid(order: Record) -> bool:
    return "confirmed_at" in order["payment"]


def missing_money(order: Record) -> int:
    """What a shopper still has to pay, once the owner has said how much arrived."""
    arrived = order["payment"].get("arrived_minor")
    return 0 if arrived is None else max(0, int(order["total_minor"]) - int(arrived))


def money_to_return(order: Record) -> int:
    payment = order["payment"]
    return 0 if "returned_at" in payment else int(payment.get("to_return_minor", 0))


def sent_back(order: Record) -> int:
    """All that the owner has ever sent back for this order."""
    payment = order["payment"]
    last = payment.get("to_return_minor", 0) if "returned_at" in payment else 0
    return int(payment.get("returned_minor", last))


def open_request(order: Record) -> Record | None:
    """A shopper's request that is not finished yet. There is never more than one."""
    wanted = ("asked", "accepted")
    return next((one for one in order.get("requests", []) if one["state"] in wanted), None)


def ended_by_itself(order: Record) -> bool:
    last = order["steps"][-1]
    return bool(last["step"] == "canceled" and last["by"] == "time")


def choices(order: Record) -> list[Step]:
    """The steps that the owner may choose now. The first one is the usual next one."""
    step, steps = order["step"], order["steps"]
    on: Step = "on_the_way" if order["delivery"]["kind"] == "area" else "ready"
    found: list[Step] = []
    if step == "to_pay":
        found = ["to_deliver", "canceled"]
    elif step == "to_check":
        found = ["to_deliver", "to_pay", "canceled"]
    elif step == "to_deliver":
        found = [on, "delivered", "canceled"]
    elif step in ("on_the_way", "ready"):
        found = ["delivered", "to_deliver", "canceled"]
    elif step == "delivered":
        found = [steps[-2]["step"]]
    elif ended_by_itself(order) and not is_paid(order) and order["details_until"] is not None:
        found = ["to_deliver"]  # the money came late
    if open_request(order):
        # First the shopper gets an answer. Then the order can end in another way.
        found = [one for one in found if one != "canceled" and step != "delivered"]
    if len(steps) >= MOST_BEFORE_THE_END:
        found = [one for one in found if not _goes_back(step, one)]
    return found


def _goes_back(step: Step, to: Step) -> bool:
    return step == "delivered" or to == "to_pay" or (step in ("on_the_way", "ready") and (
        to == "to_deliver"
    ))  # fmt: skip


async def find_real(store: StoreData, number: int) -> Record:
    order = await store.find_one("orders", {"number": number})
    if order is None:
        raise not_found()
    if order["is_test"]:
        raise AppError(
            409,
            "test_order",
            "This order is a test.",
            "Mark it as done, or cancel it.",
            work_saved=True,
        )
    return order


def _not_allowed() -> AppError:
    return AppError(
        409,
        "step_not_allowed",
        "This order cannot go there from its present step.",
        "Look at it again, then decide.",
        work_saved=True,
    )


def _state(step: Step) -> str:
    return {"delivered": "done", "canceled": "canceled"}.get(step, "new")


def _later(order: Record, now: datetime) -> datetime:
    """How long the shopper's details stay while an order is open."""
    placed: datetime = order["created_at"]
    return max(placed + OPEN_LASTS, now + DETAILS_LAST)


async def change_step(store: StoreData, number: int, wish: NextStep, user_id: UUID) -> Record:
    """The owner's change. `wish.revision` is what they looked at while deciding."""
    order = await find_real(store, number)
    if wish.revision != revision_of(order):
        raise changed()
    step, to, now = order["step"], wish.to, datetime.now(UTC)
    if to not in choices(order):
        raise _not_allowed()
    payment = dict(order["payment"])
    fields: Record = {}
    gone: list[str] = []
    stock: list[Change | Remove] = []
    confirms = step in (*UNPAID, "canceled") and to == "to_deliver"
    if to == "delivered" and payment["kind"] == "cash" and not is_paid(order):
        if wish.paid is None:
            raise _ask_for_money()
        confirms = wish.paid
    elif wish.paid is not None or (wish.arrived_minor is not None and not confirms):
        raise _not_allowed()  # money is only confirmed where the table says so
    papers: list[Numbered] = []
    if confirms:
        _confirm(payment, order, wish.arrived_minor, now)
        about, selling = await store.about(), await ways(store)
        # An order never has two of them, whatever happened before.
        if not await store.find_one("receipts", {"order_id": order["_id"], "kind": "paid"}):
            papers = [receipt_of(order, payment["arrived_minor"], about, selling, now)]
    if to == "to_pay":
        fields["pay_until"] = now + timedelta(hours=(await ways(store))["pay_hours"])
    elif "pay_until" in order:
        gone.append("pay_until")
    if to == "canceled":
        stock = [*returning(order.get("stock_taken", [])), *giving_back(order)]
        _give_back(payment)
    elif step == "canceled":
        stock = [*taking(order.get("stock_taken", [])), *using_again(order)]
    if to in ENDED:
        fields["ended_at"] = now
    elif step in ENDED:
        gone.append("ended_at")
    if order["details_until"] is not None and not open_request(order):
        if to in ENDED:
            fields["details_until"] = now + DETAILS_LAST
        elif step in ENDED:
            fields["details_until"] = _later(order, now)
    if payment != order["payment"]:
        fields["payment"] = payment
    return await _save(
        store, order, to, "owner", wish.note, now, fields, gone, [*stock, *papers], user_id
    )


def _ask_for_money() -> AppError:
    return AppError(
        422,
        "invalid_input",
        "Some details need fixing.",
        "Say whether you received the money.",
        fields={"paid": "Choose yes or no."},
    )


def _confirm(payment: Record, order: Record, arrived: int | None, now: datetime) -> None:
    total = int(order["total_minor"])
    payment["arrived_minor"] = total if arrived is None else arrived
    payment["confirmed_at"] = now
    if payment["arrived_minor"] > total:
        payment["to_return_minor"] = payment["arrived_minor"] - total


def _give_back(payment: Record) -> None:
    """All that arrived, without what was sent back before."""
    if "confirmed_at" not in payment:
        return
    before = sent_back({"payment": payment})
    if payment["arrived_minor"] > before:
        payment["to_return_minor"] = payment["arrived_minor"] - before
        payment["returned_minor"] = before
        payment.pop("returned_at", None)


async def _save(
    store: StoreData,
    order: Record,
    to: Step,
    by: Literal["shopper", "owner", "time"],
    note: str,
    now: datetime,
    fields: Record,
    gone: list[str],
    parts: Sequence[Change | Remove | Numbered],
    user_id: UUID | None = None,
) -> Record:
    """The step, the stock, and the history, or nothing at all."""
    number, step, seen = order["number"], order["step"], revision_of(order)
    entry: Record = {"step": to, "at": now, "by": by, "note": note}
    if user_id:
        entry["user_id"] = user_id
    fields = {
        **fields,
        "step": to,
        "state": _state(to),
        "state_changed_at": now,
        "revision": seen + 1,
    }
    update: dict[str, Any] = {"$set": fields, "$push": {"steps": entry}}
    if gone:
        update["$unset"] = dict.fromkeys(gone, "")
    same = {"number": number, "step": step, "revision": seen}
    event = new_event("order.step", user_id=user_id, number=number, before=step, after=to, by=by)
    try:
        await store.save_together(
            Change("orders", same, update, required=True),
            *parts,
            Insert("events", [event]),
            # A corrected payment number is no new step.
            *([Tell(order["_id"], to)] if order["customer_email"] and to != step else []),
        )
    except ConditionFailed as problem:
        if str(problem) == "stock":
            raise AppError(
                409,
                "not_available",
                "There are not enough pieces any more.",
                "Look at your stock, or send the money back.",
                work_saved=True,
            ) from None
        raise changed() from None  # another window was a moment faster
    kept = {name: value for name, value in order.items() if name not in gone}
    return {**kept, **fields, "steps": [*order["steps"], entry]}


async def note_returned(store: StoreData, number: int, wish: Returned, user_id: UUID) -> Record:
    """The owner has sent the money back, and says how."""
    order = await find_real(store, number)
    if wish.revision != revision_of(order):
        raise changed()
    amount, payment = money_to_return(order), dict(order["payment"])
    if wish.arrived_minor is not None:
        if not ended_by_itself(order) or is_paid(order):
            raise _not_allowed()
        amount = wish.arrived_minor
        payment |= {"arrived_minor": amount, "confirmed_at": datetime.now(UTC)}
    if not amount:
        raise AppError(
            409,
            "nothing_to_return",
            "No money has to go back.",
            "Look at the order again.",
            work_saved=True,
        )
    now = datetime.now(UTC)
    # Kept if there was one before, such as for the extra money of an order canceled later.
    notes = [one for one in (payment.get("returned_note"), wish.note) if one]
    payment = {
        **payment,
        "to_return_minor": amount,
        "returned_minor": sent_back(order) + amount,
        "returned_at": now,
        "returned_note": "; ".join(notes)[-200:],
    }
    fields = {"payment": payment, "revision": wish.revision + 1}
    step = order["step"]
    event = new_event(
        "order.step", user_id=user_id, number=number, before=step, after=step, by="owner",
        returned=True,
    )  # fmt: skip
    same = {"number": number, "revision": wish.revision}
    try:
        await store.save_together(
            Change("orders", same, {"$set": fields}, required=True),
            *await money_back(store, {**order, **fields}, payment["returned_minor"], now),
            Insert("events", [event]),
        )
    except ConditionFailed:
        raise changed() from None
    return {**order, **fields}


def clean_reference(text: str) -> str | None:
    """A payment number, as each service writes it, without spaces. None if it cannot be one."""
    plain = re.sub(r"\s", "", clean_line(text)).upper()
    return plain if REFERENCE.fullmatch(plain) else None


async def report_payment(store: StoreData, order_id: UUID, reference: str) -> bool:
    """The shopper says that they paid. This never says that the money arrived.

    False if the order does not wait for a payment any more, or if the number was changed too often.
    """
    for _ in range(TRIES):
        order = await store.find_one("orders", {"_id": order_id})
        if order is None or order["step"] not in UNPAID or order["payment"]["kind"] == "cash":
            return False
        if order["step"] == "to_check" and order["payment"].get("reference") == reference:
            return True  # the button was pressed twice
        if len(order["steps"]) >= MOST_OF_SHOPPER:
            return False
        now = datetime.now(UTC)
        payment = {**order["payment"], "reference": reference, "reported_at": now}
        gone = ["pay_until"] if "pay_until" in order else []
        try:
            await _save(
                store, order, "to_check", "shopper", "", now, {"payment": payment}, gone, []
            )
        except AppError:
            continue  # the owner changed it in this moment. Look again.
        return True
    return False


async def cancel_unpaid(store: StoreData, order_id: UUID) -> bool:
    """The shopper changed their mind. False if it is too late for that (FR-424)."""
    return await _end(store, order_id, "shopper", datetime.now(UTC))


async def end_unpaid(store: StoreData, order_id: UUID, now: datetime) -> bool:
    """Nobody paid in time. A payment number that was written in this moment comes first."""
    return await _end(store, order_id, "time", now)


async def _end(
    store: StoreData, order_id: UUID, by: Literal["shopper", "time"], now: datetime
) -> bool:
    for _ in range(TRIES):
        order = await store.find_one("orders", {"_id": order_id})
        if order is None or order["is_test"] or order["step"] != "to_pay":
            return False
        if by == "time" and order["pay_until"] > now:
            return False
        fields: Record = {"ended_at": now}
        if order["details_until"] is not None:
            fields["details_until"] = now + DETAILS_LAST
        pieces = [*returning(order.get("stock_taken", [])), *giving_back(order)]
        try:
            await _save(store, order, "canceled", by, "", now, fields, ["pay_until"], pieces)
        except AppError:
            continue  # somebody changed it in this moment. Look again.
        return True
    return False
