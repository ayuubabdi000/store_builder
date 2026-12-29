"""Help with an order, and giving something back (005, Story 9, FR-444 to FR-448, FR-451).

The shopper asks, and only the owner answers. The order keeps its step: sales, stock, and the steps
mean the same as before. At most one request is open at a time.
"""

import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal, Self
from uuid import UUID, uuid4

from pydantic import BeforeValidator, Field, model_validator

from store_builder.agents.schemas import Strict
from store_builder.commerce.order_states import changed, revision_of
from store_builder.commerce.order_steps import find_real, money_to_return, open_request, sent_back
from store_builder.commerce.orders import DETAILS_LAST, OPEN_LASTS, TRIES
from store_builder.commerce.selling import ways
from store_builder.commerce.stock import pieces_of, returning, taking
from store_builder.core.database import Change, ConditionFailed, Insert, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.workspaces.text import clean_text

Reason = Literal["not_arrived", "damaged", "wrong", "not_wanted"]
MOST_REQUESTS = 5
MOST_TEXT = 500
REPORTABLE = timedelta(days=30)  # after delivery, whatever the owner has set
UNITS = (
    (re.compile(r"minute|daqiiq", re.IGNORECASE), timedelta(minutes=1)),
    (re.compile(r"hour|saac", re.IGNORECASE), timedelta(hours=1)),
    (re.compile(r"week|toddobaad|usbuuc", re.IGNORECASE), timedelta(weeks=1)),
)
Text = Annotated[str, BeforeValidator(lambda v: clean_text(v) if isinstance(v, str) else v)]


class Reply(Strict):
    do: Literal["accept", "refuse", "finish"]
    revision: int = Field(ge=1, le=1_000_000)
    way: Literal["money", "replace"] | None = None
    money_minor: int | None = Field(default=None, ge=1, le=100_000_000)
    reply: Text = Field(default="", max_length=MOST_TEXT)
    back_to_stock: bool = False

    @model_validator(mode="after")
    def says_everything(self) -> Self:
        if self.do == "refuse" and len(self.reply) < 3:
            raise ValueError("Write a reason. The shopper reads it.")
        if self.do == "accept" and self.way is None:
            raise ValueError("Choose money back or a new product.")
        if self.do == "accept" and self.way == "money" and self.money_minor is None:
            raise ValueError("Write how much goes back.")
        return self


def promised(time: str) -> timedelta:
    """How long a delivery takes, as its owner wrote it, such as "1 to 2 days"."""
    numbers = re.findall(r"\d{1,3}", time)
    unit = next((length for word, length in UNITS if word.search(time)), timedelta(days=1))
    return min(max(int(one) for one in numbers) * unit if numbers else unit, timedelta(days=60))


def reasons_now(order: Record, return_days: int, now: datetime) -> list[Reason]:
    """What a shopper can say at this moment. Each reason is offered only in its time."""
    if order["is_test"] or order["details_until"] is None or order["details_until"] <= now:
        return []
    if open_request(order) or len(order.get("requests", [])) >= MOST_REQUESTS:
        return []
    step, by_area = order["step"], order["delivery"]["kind"] == "area"
    if step == "on_the_way" and by_area:
        since = order["steps"][-1]["at"]
        return ["not_arrived"] if now >= since + promised(order["delivery"]["time"]) else []
    if step != "delivered" or now > order["ended_at"] + REPORTABLE:
        return []
    found: list[Reason] = ["damaged", "wrong", "not_arrived"]
    days = order.get("return_days", return_days)
    if days and now <= order["ended_at"] + timedelta(days=days):
        found.append("not_wanted")
    return found


def _about(order: Record, wanted: Mapping[int, int]) -> list[Record]:
    """The lines of the order that somebody has chosen, or nothing if that cannot be."""
    items = []
    for index, quantity in sorted(wanted.items()):
        if not 0 <= index < len(order["items"]):
            return []
        line = order["items"][index]
        if not 1 <= quantity <= line["quantity"]:
            return []
        items.append({**{k: line[k] for k in ("product_id", "variant_id")}, "quantity": quantity})
    return items


async def ask(
    store: StoreData,
    order_id: UUID,
    reason: str,
    wanted: Mapping[int, int],
    text: str,
    photos: Sequence[bytes] = (),
) -> bool:
    """The shopper says what is wrong. False if this is not possible (any more)."""
    for _ in range(TRIES):
        order = await store.find_one("orders", {"_id": order_id})
        now = datetime.now(UTC)
        if order is None or order["is_test"]:
            return False
        items = _about(order, wanted)
        days = (await ways(store))["return_days"]
        if reason not in reasons_now(order, days, now) or not items or len(text) > MOST_TEXT:
            return False
        request: Record = {
            "id": uuid4(),
            "at": now,
            "reason": reason,
            "items": items,
            "text": text,
            "state": "asked",
            **({"photos": len(photos)} if photos else {}),
        }
        kept = Insert(
            "request_photos",
            [
                {
                    "_id": uuid4(),
                    "order_id": order_id,
                    "request_id": request["id"],
                    "data": data,
                    "at": now,
                }
                for data in photos
            ],
        )
        fields = {
            "requests": [*order.get("requests", []), request],
            # The time for deleting waits until somebody has answered (FR-427).
            "details_until": now + OPEN_LASTS,
        }
        if await _save(store, order, fields, None, "asked", [kept]):
            return True
    return False


async def say_how_it_was(store: StoreData, order_id: UUID, good: bool, text: str) -> bool:
    """Once, after delivery. Only the owner sees it (FR-451)."""
    for _ in range(TRIES):
        order = await store.find_one("orders", {"_id": order_id})
        if order is None or not can_answer(order) or len(text) > MOST_TEXT:
            return False
        answer = {"good": good, "text": text, "at": datetime.now(UTC)}
        if await _save(store, order, {"answer": answer}):
            return True
    return False


def can_answer(order: Record) -> bool:
    known = order["details_until"] is not None and order["details_until"] > datetime.now(UTC)
    return known and order.get("step") == "delivered" and "answer" not in order


def most_money(order: Record, request: Record) -> int:
    """The chosen products and the delivery, and never more than what is left of the payment."""
    lines = {(line["product_id"], line["variant_id"]): line for line in order["items"]}

    def cost(product_id: UUID, variant_id: UUID | None, pieces: int) -> int:
        """Without the part of the discount that belongs to these pieces."""
        line = lines[product_id, variant_id]
        less = line.get("discount_minor", 0) * pieces // line["quantity"]
        return int(line["unit_price_minor"] * pieces - less)

    goods = sum(cost(i["product_id"], i["variant_id"], i["quantity"]) for i in request["items"])
    left = order["payment"].get("arrived_minor", 0) - sent_back(order) - money_to_return(order)
    return max(0, min(goods + int(order["delivery"]["price_minor"]), left))


async def answer(
    store: StoreData, number: int, request_id: UUID, wish: Reply, user_id: UUID
) -> Record:
    """The owner's answer, with the money and the stock in the same moment, or nothing at all."""
    order = await find_real(store, number)
    request = next((one for one in order.get("requests", []) if one["id"] == request_id), None)
    if request is None:
        raise not_found()
    if wish.revision != revision_of(order):
        raise changed()
    before, now = request["state"], datetime.now(UTC)
    if before != ("accepted" if wish.do == "finish" else "asked"):
        raise AppError(
            409,
            "request_over",
            "This request is answered already.",
            "Look at the order again.",
            work_saved=True,
        )
    fields: Record = {}
    new: Record
    stock: list[Change] = []
    if wish.do == "accept":
        new = {"state": "accepted", "way": wish.way, "answered_at": now}
        if wish.way == "money":
            fields["payment"] = _owe(order, request, wish.money_minor or 0)
            new["money_minor"] = wish.money_minor
        else:
            counted = await pieces_of(store, [one["product_id"] for one in request["items"]])
            stock = taking(
                one for one in request["items"]
                if (one["product_id"], one["variant_id"]) in counted
            )  # fmt: skip
    elif wish.do == "refuse":
        new = {"state": "refused", "answered_at": now}
    else:
        if request["way"] == "money" and money_to_return(order):
            raise AppError(
                409,
                "money_first",
                "The money has not gone back yet.",
                "Send it back and note it here, then finish this.",
                work_saved=True,
            )
        new = {"state": "finished", "back_to_stock": wish.back_to_stock, "finished_at": now}
        if wish.back_to_stock:
            stock = returning(_counted(order, request["items"]))
    if wish.do != "finish" and wish.reply:
        new["reply"] = wish.reply
    if new["state"] in ("refused", "finished"):
        fields["details_until"] = now + DETAILS_LAST
    fields["requests"] = [
        {**one, **new} if one["id"] == request_id else one for one in order["requests"]
    ]
    try:
        saved = await _save(store, order, fields, before, new["state"], stock, user_id)
    except NotEnough:
        raise AppError(
            409,
            "not_available",
            "There are not enough pieces for a new one.",
            "Look at your stock, or send the money back.",
            work_saved=True,
        ) from None
    if not saved:
        raise changed()
    return {**order, **fields, "revision": wish.revision + 1}


def _owe(order: Record, request: Record, amount: int) -> Record:
    most = most_money(order, request)
    if amount > most:
        raise AppError(
            422,
            "invalid_input",
            "Some details need fixing.",
            "That is more than the shopper paid for these products and the delivery."
            if most
            else "No money arrived for this order, so none can go back.",
            fields={"money_minor": "Write a smaller sum." if most else "Choose a new product."},
        )
    payment = {**order["payment"], "to_return_minor": money_to_return(order) + amount}
    payment["returned_minor"] = sent_back(order)
    payment.pop("returned_at", None)
    return payment


def _counted(order: Record, items: Sequence[Record]) -> list[Record]:
    """Only what was taken from the stock can go back to it."""
    taken = {(one["product_id"], one["variant_id"]) for one in order.get("stock_taken", [])}
    return [one for one in items if (one["product_id"], one["variant_id"]) in taken]


class NotEnough(Exception):
    """The stock has fewer pieces than a replacement needs."""


async def _save(
    store: StoreData,
    order: Record,
    fields: Record,
    before: str | None = None,
    after: str | None = None,
    parts: Sequence[Change | Insert] = (),
    user_id: UUID | None = None,
) -> bool:
    """False if somebody else changed the order in this moment."""
    seen = revision_of(order)
    update: dict[str, Any] = {"$set": {**fields, "revision": seen + 1}}
    events = []
    if after:
        about = {"number": order["number"], "before": before, "after": after}
        events = [new_event("order.request", user_id=user_id, **about)]
    try:
        await store.save_together(
            Change("orders", {"_id": order["_id"], "revision": seen}, update, required=True),
            *parts,
            Insert("events", events),
        )
    except ConditionFailed as problem:
        if str(problem) == "stock":
            raise NotEnough from None
        return False
    return True
