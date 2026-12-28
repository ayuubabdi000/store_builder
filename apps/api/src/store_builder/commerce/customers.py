"""Everybody whose details a store still has. Calculated from the orders, and never saved.

In an address a customer is "the shopper of order 17", so that no name or email address is ever in
an address or a record of visits (NFR-202).
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query, Request

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.order_routes import (
    HELP,
    PAGE,
    OwnerOrder,
    PageNumber,
    order_open,
    order_view,
)
from store_builder.commerce.order_steps import ENDED
from store_builder.core.database import LeavingData, Record
from store_builder.core.errors import not_found
from store_builder.core.events import new_event
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/customers", tags=["customers"])
MOST = 1000  # orders of one person that are listed
# One person: the same phone number, or for tests the same email address (005, FR-421).
WHO: Record = {"$cond": ["$is_test", "$customer_email", "$customer_phone"]}
# A real order counts once its money has arrived.
COUNTS: Record = {
    "$and": [
        {"$ne": ["$state", "canceled"]},
        {"$or": ["$is_test", {"$gt": ["$payment.confirmed_at", None]}]},
    ]
}
# The newest order comes first.
SUMS: Record = {
    "order": {"$first": "$number"},
    "name": {"$first": "$customer_name"},
    "email": {"$first": "$customer_email"},
    "phone": {"$first": "$customer_phone"},
    "is_test": {"$first": "$is_test"},
    "currency": {"$first": "$currency"},
    "last_at": {"$first": "$created_at"},
    "orders": {"$sum": 1},
    "total_minor": {"$sum": {"$cond": [COUNTS, "$total_minor", 0]}},
}


class Customer(Strict):
    order: int  # the number of the newest order, which names this customer in an address
    name: str
    email: str | None
    phone: str | None
    is_test: bool
    currency: str
    orders: int
    total_minor: int  # without canceled orders, and without unpaid real ones
    last_at: datetime


class CustomerList(Strict):
    total: int
    customers: list[Customer]
    without_details: int  # orders whose shopper is not known any more


class OneCustomer(Strict):
    customer: Customer
    orders: list[OwnerOrder]


class Forgotten(Strict):
    orders: int  # how many lost the name and email address


def _known() -> Record:
    # Hidden from the first moment, even if the worker has not deleted them yet.
    return {"details_until": {"$gt": datetime.now(UTC)}, "customer_name": {"$type": "string"}}


def _customer(found: Record) -> Customer:
    return Customer(**{name: found[name] for name in Customer.model_fields})


def _theirs(order: Record) -> Record:
    key = "customer_email" if order["is_test"] else "customer_phone"
    return {"is_test": order["is_test"], key: order[key]}


@router.get("")
async def read(workspace: Workspace, page: Annotated[PageNumber, Query()] = 1) -> CustomerList:
    """Who ordered last comes first."""
    store, known = workspace.store, _known()
    people = [
        {"$match": known},
        {"$sort": {"number": -1}},
        {"$group": {"_id": WHO, **SUMS}},
    ]
    counted = await store.aggregate("orders", [*people, {"$count": "total"}])
    found = await store.aggregate(
        "orders",
        [*people, {"$sort": {"order": -1}}, {"$skip": (page - 1) * PAGE}, {"$limit": PAGE}],
    )
    others = await store.aggregate("orders", [{"$match": {"$nor": [known]}}, {"$count": "total"}])
    return CustomerList(
        total=counted[0]["total"] if counted else 0,
        customers=[_customer(one) for one in found],
        without_details=others[0]["total"] if others else 0,
    )


@router.get("/{number}")
async def one(number: int, workspace: Workspace) -> OneCustomer:
    """The shopper who placed this order, with all their orders."""
    store, known = workspace.store, _known()
    order = await store.find_one("orders", {**known, "number": number})
    if order is None:
        raise not_found()
    theirs = {**known, **_theirs(order)}
    [found] = await store.aggregate(
        "orders",
        [{"$match": theirs}, {"$sort": {"number": -1}}, {"$group": {"_id": None, **SUMS}}],
    )
    orders = await store.find("orders", theirs, sort=[("number", -1)], limit=MOST)
    return OneCustomer(customer=_customer(found), orders=[order_view(each) for each in orders])


@router.post("/{number}/forget")
async def forget(
    number: int, workspace: Workspace, user: CurrentUser, request: Request
) -> Forgotten:
    """Deletes the details from all orders of this person. The orders stay."""
    store = workspace.store
    order = await store.find_one("orders", {**_known(), "number": number})
    if order is None:
        raise not_found()
    if not order["is_test"]:
        still_open = {**_theirs(order), "$or": [{"step": {"$nin": list(ENDED)}}, HELP]}
        if await store.find_one("orders", still_open):
            raise order_open()
    leaving: LeavingData = request.app.state.leaving
    event = new_event("customer.forgotten", user_id=user.id)
    count = await leaving.forget_customer(store.store_id, number, event)
    if count == 0:
        raise not_found()
    return Forgotten(orders=count)
