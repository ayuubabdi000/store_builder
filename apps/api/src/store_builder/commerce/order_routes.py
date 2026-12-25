"""The owner's list of test orders. It can only be read (FR-041)."""

from datetime import UTC, datetime

from fastapi import APIRouter

from store_builder.agents.schemas import Strict
from store_builder.commerce.orders import OrderLine, order_lines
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
