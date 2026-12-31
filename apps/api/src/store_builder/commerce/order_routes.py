"""The owner's orders: pages, search, and forgetting.

Tests have states, and real orders have steps.
"""

import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import Field, StringConstraints

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce import requests
from store_builder.commerce.order_states import (
    State,
    change_state,
    in_state,
    revision_of,
    state_of,
)
from store_builder.commerce.order_steps import (
    ENDED,
    NextStep,
    Returned,
    Step,
    change_step,
    choices,
    clean_reference,
    is_paid,
    missing_money,
    money_to_return,
    note_returned,
    open_request,
    sent_back,
)
from store_builder.commerce.orders import OrderLine, code_of, discount_of, order_lines
from store_builder.commerce.selling import ways
from store_builder.core.database import LeavingData, Record, SilentData, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.shopping.links import address_of
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.names import Names, names_of

router = APIRouter(prefix="/workspaces/{workspace_id}/orders", tags=["orders"])
PAGE = 25
NUMBER = re.compile(r"#?([0-9]{1,9})")
PageNumber = Annotated[int, Field(ge=1, le=10_000)]


# Money that has to go back, until the owner has noted that it was sent.
OWED: Record = {"payment.to_return_minor": {"$gt": 0}, "payment.returned_at": {"$exists": False}}


HELP: Record = {"requests": {"$elemMatch": {"state": {"$in": ["asked", "accepted"]}}}}
SLOW = timedelta(days=3)


class Delivery(Strict):
    kind: Literal["area", "collect"]
    name: str
    price_minor: int
    time: str


class Payment(Strict):
    """Whom the shopper paid, and what is known about it."""

    kind: Literal["mobile", "bank", "cash"]
    service: str = ""
    number: str = ""
    name: str = ""
    reference: str | None = None  # deleted with the shopper's other details
    reference_changed: bool = False
    reported_at: datetime | None = None
    arrived_minor: int | None = None
    confirmed_at: datetime | None = None
    returned_minor: int = 0  # what the owner has sent back
    returned_at: datetime | None = None
    returned_note: str = ""


class StepDone(Strict):
    step: Step
    at: datetime
    by: Literal["shopper", "owner", "time"]
    note: str
    who: str | None = None  # only in a store with helpers


class RequestItem(Strict):
    product_name: str
    variant_label: str
    quantity: int


class HelpRequest(Strict):
    """What a shopper said is wrong, and how it goes on."""

    id: UUID
    at: datetime
    reason: requests.Reason
    items: list[RequestItem]
    text: str
    state: Literal["asked", "accepted", "refused", "finished"]
    most_minor: int  # that can go back for it
    way: Literal["money", "replace"] | None = None
    reply: str = ""
    money_minor: int | None = None
    back_to_stock: bool | None = None
    answered_at: datetime | None = None
    finished_at: datetime | None = None
    photos: list[UUID] = Field(default_factory=list)  # deleted with the shopper's other details


class HowItWas(Strict):
    good: bool
    text: str
    at: datetime


class RealPart(Strict):
    """What only a real order has."""

    step: Step
    choices: list[Step]  # what the owner may choose now
    steps: list[StepDone]
    customer_phone: str | None
    customer_address: str | None
    delivery: Delivery
    payment: Payment
    goods_minor: int
    paid: bool
    missing_minor: int
    to_return_minor: int
    pay_until: datetime | None
    details_until: datetime | None
    requests: list[HelpRequest]
    answer: HowItWas | None


class OwnerOrder(Strict):
    number: int
    state: State
    revision: int  # named again with each change, so that nothing unseen is overwritten
    state_changed_at: datetime | None
    customer_name: str | None  # both are deleted after 30 days
    customer_email: str | None
    currency: str
    items: list[OrderLine]
    code: str | None  # that the shopper used
    discount_minor: int
    total_minor: int
    created_at: datetime
    real: RealPart | None  # nothing for a test


class OneOrder(OwnerOrder):
    # Other orders with the same payment number. One payment may have been used twice.
    same_reference: list[int]
    mail_silent: bool  # our emails do not reach this shopper, so the owner has to call


class Waiting(Strict):
    """How many real orders are at each place. Several of them wait for the owner."""

    to_check: int = 0
    to_deliver: int = 0
    under_way: int = 0  # on the way, or ready to collect
    to_return: int = 0
    to_pay: int = 0
    delivered: int = 0
    canceled: int = 0
    # Payments that wait for the owner longer than a shopper has for paying.
    late: int = 0
    requests: int = 0  # for help, that wait for an answer or for their end
    slow_requests: int = 0  # without an answer for three days


class Counts(Strict):
    new: int = 0
    done: int = 0
    canceled: int = 0


class OrderList(Strict):
    counts: Counts  # of all orders of the store
    waiting: Waiting | None  # nothing until the first real order
    total: int  # how many this choice has, on all pages
    orders: list[OwnerOrder]


class Search(Strict):
    # Sent in the body, so that no name is in an address or a record of visits (NFR-202).
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    page: PageNumber = 1


class NewState(Strict):
    state: State
    revision: int = Field(ge=1, le=1_000_000)


def _known(order: Record) -> bool:
    # Hidden from the first moment, even if the worker has not deleted them yet.
    until = order["details_until"]
    return until is not None and until > datetime.now(UTC)


def _real_part(order: Record, known: bool, names: Names | None) -> RealPart | None:
    if order["is_test"]:
        return None
    payment, back = order["payment"], money_to_return(order)
    same = ("kind", "service", "number", "name", "reported_at", "arrived_minor", "confirmed_at",
            "returned_at", "returned_note")  # fmt: skip
    reported = [one for one in order["steps"] if one["step"] == "to_check"]
    return RealPart(
        step=order["step"],
        choices=choices(order),
        steps=[
            StepDone(
                **{name: value for name, value in one.items() if name != "user_id"},
                who=names.of(one.get("user_id")) if names else None,
            )
            for one in order["steps"]
        ],
        customer_phone=order["customer_phone"] if known else None,
        customer_address=order["customer_address"] if known else None,
        delivery=Delivery(**order["delivery"]),
        payment=Payment(
            **{name: payment[name] for name in same if name in payment},
            reference=payment.get("reference") if known else None,
            reference_changed=len(reported) > 1,
            returned_minor=sent_back(order),
        ),
        goods_minor=order["goods_minor"],
        paid=is_paid(order),
        missing_minor=missing_money(order),
        to_return_minor=back,
        pay_until=order.get("pay_until"),
        details_until=order["details_until"] if known else None,
        requests=[_request(order, one) for one in order.get("requests", [])],
        answer=HowItWas(**order["answer"]) if "answer" in order else None,
    )


def _request(order: Record, one: Record) -> HelpRequest:
    names = {(line["product_id"], line["variant_id"]): line for line in order["items"]}
    lines = [(names[i["product_id"], i["variant_id"]], i["quantity"]) for i in one["items"]]
    items = [
        RequestItem(
            product_name=line["product_name"],
            variant_label=line["variant_label"],
            quantity=quantity,
        )
        for line, quantity in lines
    ]
    most = requests.most_money(order, one)
    about = {name: value for name, value in one.items() if name not in ("items", "photos")}
    return HelpRequest(**about, items=items, most_minor=most)


def order_view(order: Record, names: Names | None = None) -> OwnerOrder:
    known = _known(order)
    return OwnerOrder(
        number=order["number"],
        state=state_of(order),
        revision=revision_of(order),
        state_changed_at=order.get("state_changed_at"),
        customer_name=order["customer_name"] if known else None,
        customer_email=order["customer_email"] if known else None,
        currency=order["currency"],
        items=order_lines(order),
        code=code_of(order),
        discount_minor=discount_of(order),
        total_minor=order["total_minor"],
        created_at=order["created_at"],
        real=_real_part(order, known, names),
    )


async def count_states(store: StoreData) -> Counts:
    groups = await store.aggregate(
        "orders", [{"$group": {"_id": {"$ifNull": ["$state", "new"]}, "count": {"$sum": 1}}}]
    )
    return Counts(**{one["_id"]: one["count"] for one in groups})


async def count_steps(store: StoreData) -> Waiting | None:
    """None if the store never had a real order."""
    groups = await store.aggregate(
        "orders",
        [
            {"$match": {"is_test": False}},
            {"$group": {"_id": "$step", "count": {"$sum": 1}}},
        ],
    )
    if not groups:
        return None
    found = {one["_id"]: one["count"] for one in groups}
    found["under_way"] = found.pop("on_the_way", 0) + found.pop("ready", 0)
    owed = await store.aggregate("orders", [{"$match": OWED}, {"$count": "total"}])
    since = datetime.now(UTC) - timedelta(hours=(await ways(store))["pay_hours"])
    slow = {"step": "to_check", "payment.reported_at": {"$lte": since}}
    late = await store.aggregate("orders", [{"$match": slow}, {"$count": "total"}])
    old = {"state": "asked", "at": {"$lte": datetime.now(UTC) - SLOW}}
    forgotten = {"requests": {"$elemMatch": old}}
    help_now = await store.aggregate("orders", [{"$match": HELP}, {"$count": "total"}])
    slowly = await store.aggregate("orders", [{"$match": forgotten}, {"$count": "total"}])
    return Waiting(
        requests=help_now[0]["total"] if help_now else 0,
        slow_requests=slowly[0]["total"] if slowly else 0,
        **found,
        to_return=owed[0]["total"] if owed else 0,
        late=late[0]["total"] if late else 0,
    )


async def _list(store: StoreData, query: Record, page: int) -> OrderList:
    counted = await store.aggregate("orders", [{"$match": query}, {"$count": "total"}])
    found = await store.aggregate(
        "orders",
        [
            {"$match": query},
            {"$sort": {"number": -1}},
            {"$skip": (page - 1) * PAGE},
            {"$limit": PAGE},
        ],
    )
    return OrderList(
        counts=await count_states(store),
        waiting=await count_steps(store),
        total=counted[0]["total"] if counted else 0,
        orders=[order_view(order) for order in found],
    )


@router.get("")
async def recent(
    workspace: Workspace,
    page: Annotated[PageNumber, Query()] = 1,
    state: State | None = None,
    step: Literal[Step, "under_way", "to_return", "requests"] | None = None,
) -> OrderList:
    """The newest ones first. `step` finds only real orders."""
    query = in_state(state) if state else {}
    if step in ("to_return", "requests"):
        query = OWED if step == "to_return" else HELP
    elif step:
        query = {"step": {"$in": ["on_the_way", "ready"]} if step == "under_way" else step}
    return await _list(workspace.store, query, page)


@router.post("/search")
async def search(body: Search, workspace: Workspace) -> OrderList:
    """By number, a part of the name, email address, or phone number, or by payment number."""
    found: list[Record] = []
    if number := NUMBER.fullmatch(body.text):
        found.append({"number": int(number[1])})
        if len(number[1]) < 4:
            return await _list(workspace.store, found[0], body.page)
    elif len(body.text) < 2:
        raise AppError(
            422,
            "invalid_input",
            "Some details need fixing.",
            "Type at least two letters, or the number of an order.",
            fields={"text": "Type at least two letters."},
        )
    part = {"$regex": re.escape(body.text), "$options": "i"}
    known = {"details_until": {"$gt": datetime.now(UTC)}}
    theirs: list[Record] = [{"customer_name": part}, {"customer_email": part}]
    # A phone number at home begins with a zero, and the saved one with the country.
    digits = re.sub(r"[\s()./+-]", "", body.text).lstrip("0")
    if re.fullmatch(r"\d{4,15}", digits):
        theirs.append({"customer_phone": {"$regex": digits}})
    if reference := clean_reference(body.text):
        theirs.append({"payment.reference": reference})
    found.append({**known, "$or": theirs})
    return await _list(workspace.store, {"$or": found}, body.page)


@router.get("/{number}")
async def one(number: int, workspace: Workspace, request: Request) -> OneOrder:
    store = workspace.store
    order = await store.find_one("orders", {"number": number})
    if order is None:
        raise not_found()
    seen = order_view(order, await names_of(store))
    if seen.real and any("photos" in each for each in order.get("requests", [])):
        kept = await store.find("request_photos", {"order_id": order["_id"]}, sort=[("_id", 1)])
        for each in seen.real.requests:
            each.photos = [photo["_id"] for photo in kept if photo["request_id"] == each.id]
    same: list[Record] = []
    if seen.real and (reference := seen.real.payment.reference):
        query = {"payment.reference": reference, "number": {"$ne": number}}
        same = await store.find("orders", query, sort=[("number", 1)], limit=10)
    silent: SilentData = request.app.state.silent
    return OneOrder(
        **dict(seen),
        same_reference=[each["number"] for each in same],
        mail_silent=bool(seen.customer_email and await silent.about(seen.customer_email)),
    )


@router.get("/{number}/photos/{photo_id}")
async def photo(number: int, photo_id: UUID, workspace: Workspace) -> Response:
    """Only for the owner, and for helpers who lead orders."""
    store = workspace.store
    order = await store.find_one("orders", {"number": number})
    query = {"_id": photo_id, "order_id": order["_id"]} if order and _known(order) else None
    found = await store.find_one("request_photos", query) if query else None
    if found is None:
        raise not_found()
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    return Response(bytes(found["data"]), headers=headers, media_type="image/webp")


@router.post("/{number}/state")
async def change(
    number: int, body: NewState, workspace: Workspace, user: CurrentUser
) -> OwnerOrder:
    return order_view(
        await change_state(workspace.store, number, body.state, body.revision, user.id)
    )


@router.post("/{number}/step")
async def step(number: int, body: NextStep, workspace: Workspace, user: CurrentUser) -> OwnerOrder:
    """Leads a real order on. Only here does money count as received."""
    order = await change_step(workspace.store, number, body, user.id)
    return order_view(order, await names_of(workspace.store))


@router.post("/{number}/returned")
async def returned(
    number: int, body: Returned, workspace: Workspace, user: CurrentUser
) -> OwnerOrder:
    """The money went back to the shopper."""
    order = await note_returned(workspace.store, number, body, user.id)
    return order_view(order, await names_of(workspace.store))


@router.post("/{number}/requests/{request_id}")
async def answer_request(
    number: int, request_id: UUID, body: requests.Reply, workspace: Workspace, user: CurrentUser
) -> OwnerOrder:
    """Yes or no to a shopper's request, and later its end."""
    order = await requests.answer(workspace.store, number, request_id, body, user.id)
    return order_view(order, await names_of(workspace.store))


class PrivateLink(Strict):
    address: str


@router.post("/{number}/link")
async def private_link(number: int, workspace: Workspace, request: Request) -> PrivateLink:
    """The shopper's own page of a real order, for somebody who lost its address."""
    store, settings = workspace.store, request.app.state.settings
    order = await store.find_one("orders", {"number": number, "is_test": False})
    name = (await store.about()).get("public_name")
    if order is None or not name:
        raise not_found()
    return PrivateLink(address=address_of(settings, name, store.store_id, order["_id"]))


def is_open(order: Record) -> bool:
    """Whether the owner still needs the details of the shopper."""
    return order["step"] not in ENDED or open_request(order) is not None


def order_open() -> AppError:
    return AppError(
        409,
        "order_open",
        "This order is not finished yet.",
        "You still need the details. First bring the order and every request for help to its end.",
        work_saved=True,
    )


@router.post("/{number}/forget", status_code=204)
async def forget(number: int, workspace: Workspace, user: CurrentUser, request: Request) -> None:
    """Deletes the shopper's details of one order. The order stays."""
    order = await workspace.store.find_one("orders", {"number": number})
    if order and not order["is_test"] and is_open(order):
        raise order_open()
    leaving: LeavingData = request.app.state.leaving
    event = new_event("shopper.forgotten", user_id=user.id, number=number)
    if not await leaving.forget_shopper(workspace.store.store_id, number, event):
        raise not_found()
