"""The owner's list of test orders (FR-041). Only a shopper's details can be deleted (FR-314)."""

from datetime import UTC, datetime

from fastapi import APIRouter, Request

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.orders import OrderLine, order_lines
from store_builder.core.database import LeavingData
from store_builder.core.errors import not_found
from store_builder.core.events import new_event
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/orders", tags=["orders"])
MOST = 100


class OwnerOrder(Strict):
    number: int
    customer_name: str | None  # both are deleted after 30 days
    customer_email: str | None
    currency: str
    items: list[OrderLine]
    total_minor: int
    created_at: datetime


class OrderList(Strict):
    total: int  # how many there are, also when not all are listed
    orders: list[OwnerOrder]


@router.get("")
async def recent(workspace: Workspace) -> OrderList:
    """The newest ones first."""
    found = await workspace.store.find("orders", {}, sort=[("number", -1)], limit=MOST)
    counted = await workspace.store.aggregate("orders", [{"$count": "total"}])
    now = datetime.now(UTC)
    orders = []
    for order in found:
        # Hidden from the first moment, even if the worker has not deleted them yet.
        known = order["details_until"] is not None and order["details_until"] > now
        orders.append(
            OwnerOrder(
                number=order["number"],
                customer_name=order["customer_name"] if known else None,
                customer_email=order["customer_email"] if known else None,
                currency=order["currency"],
                items=order_lines(order),
                total_minor=order["total_minor"],
                created_at=order["created_at"],
            )
        )
    return OrderList(total=counted[0]["total"] if counted else 0, orders=orders)


@router.post("/{number}/forget", status_code=204)
async def forget(number: int, workspace: Workspace, user: CurrentUser, request: Request) -> None:
    """Deletes the name and email address of one order. The order stays."""
    leaving: LeavingData = request.app.state.leaving
    event = new_event("shopper.forgotten", user_id=user.id, number=number)
    if not await leaving.forget_shopper(workspace.store.store_id, number, event):
        raise not_found()
