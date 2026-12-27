"""The owner's orders: pages, search, states (FR-201 to FR-207), and forgetting (FR-314)."""

import re
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import Field, StringConstraints

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.order_states import (
    State,
    change_state,
    in_state,
    revision_of,
    state_of,
)
from store_builder.commerce.orders import OrderLine, order_lines
from store_builder.core.database import LeavingData, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/orders", tags=["orders"])
PAGE = 25
NUMBER = re.compile(r"#?([0-9]{1,9})")
PageNumber = Annotated[int, Field(ge=1, le=10_000)]


class OwnerOrder(Strict):
    number: int
    state: State
    revision: int  # named again with each change, so that nothing unseen is overwritten
    state_changed_at: datetime | None
    customer_name: str | None  # both are deleted after 30 days
    customer_email: str | None
    currency: str
    items: list[OrderLine]
    total_minor: int
    created_at: datetime


class Counts(Strict):
    new: int = 0
    done: int = 0
    canceled: int = 0


class OrderList(Strict):
    counts: Counts  # of all orders of the store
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


def order_view(order: Record) -> OwnerOrder:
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
        total_minor=order["total_minor"],
        created_at=order["created_at"],
    )


async def count_states(store: StoreData) -> Counts:
    groups = await store.aggregate(
        "orders", [{"$group": {"_id": {"$ifNull": ["$state", "new"]}, "count": {"$sum": 1}}}]
    )
    return Counts(**{one["_id"]: one["count"] for one in groups})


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
        total=counted[0]["total"] if counted else 0,
        orders=[order_view(order) for order in found],
    )


@router.get("")
async def recent(
    workspace: Workspace,
    page: Annotated[PageNumber, Query()] = 1,
    state: State | None = None,
) -> OrderList:
    """The newest ones first."""
    return await _list(workspace.store, in_state(state) if state else {}, page)


@router.post("/search")
async def search(body: Search, workspace: Workspace) -> OrderList:
    """By number, or by a part of the name or email address."""
    if number := NUMBER.fullmatch(body.text):
        return await _list(workspace.store, {"number": int(number[1])}, body.page)
    if len(body.text) < 2:
        raise AppError(
            422,
            "invalid_input",
            "Some details need fixing.",
            "Type at least two letters, or the number of an order.",
            fields={"text": "Type at least two letters."},
        )
    part = {"$regex": re.escape(body.text), "$options": "i"}
    query = {
        "details_until": {"$gt": datetime.now(UTC)},
        "$or": [{"customer_name": part}, {"customer_email": part}],
    }
    return await _list(workspace.store, query, body.page)


@router.get("/{number}")
async def one(number: int, workspace: Workspace) -> OwnerOrder:
    order = await workspace.store.find_one("orders", {"number": number})
    if order is None:
        raise not_found()
    return order_view(order)


@router.post("/{number}/state")
async def change(
    number: int, body: NewState, workspace: Workspace, user: CurrentUser
) -> OwnerOrder:
    return order_view(
        await change_state(workspace.store, number, body.state, body.revision, user.id)
    )


@router.post("/{number}/forget", status_code=204)
async def forget(number: int, workspace: Workspace, user: CurrentUser, request: Request) -> None:
    """Deletes the name and email address of one order. The order stays."""
    leaving: LeavingData = request.app.state.leaving
    event = new_event("shopper.forgotten", user_id=user.id, number=number)
    if not await leaving.forget_shopper(workspace.store.store_id, number, event):
        raise not_found()
