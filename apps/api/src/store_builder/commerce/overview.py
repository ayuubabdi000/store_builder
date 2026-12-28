"""How a store does (FR-208 to FR-212). Calculated from its orders each time, and never saved."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from store_builder.agents.schemas import Strict
from store_builder.commerce.order_routes import Waiting, count_states, count_steps
from store_builder.commerce.order_states import State, state_of
from store_builder.commerce.order_steps import Step
from store_builder.commerce.stock import running_out
from store_builder.core.database import Record, StoreData, UnknownZone
from store_builder.core.errors import AppError
from store_builder.deployments.service import DEPLOYMENTS
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/overview", tags=["overview"])
MOST = 5  # best sellers, and latest orders
# Tests count until there is a real order, and never together with one (005, FR-421).
TESTS: Record = {"is_test": True, "state": {"$ne": "canceled"}}
PAID: Record = {
    "is_test": False,
    "state": {"$ne": "canceled"},
    "payment.confirmed_at": {"$exists": True},
}


class Compared(Strict):
    now: int
    before: int  # in the same number of days before


class Day(Strict):
    day: date
    sales: int
    orders: int


class BestSeller(Strict):
    product_id: UUID
    name: str  # as in its newest order
    pieces: int
    sales: int


class Latest(Strict):
    number: int
    state: State
    step: Step | None  # nothing for a test
    total_minor: int
    created_at: datetime


class Attention(Strict):
    new_orders: int  # tests, while there is no real order
    waiting: Waiting | None
    sold_out: int  # products of which at least one version is
    almost_sold_out: int


class Overview(Strict):
    tests: bool  # whether all of these numbers are of tests
    published: bool  # it was online at least once
    currency: str | None  # nothing before the first order
    days: Literal[7, 30]
    sales: Compared
    orders: Compared
    by_day: list[Day]
    best_sellers: list[BestSeller]
    latest: list[Latest]
    attention: Attention


async def overview_of(store: StoreData, days: Literal[7, 30], zone: str, now: datetime) -> Overview:
    period = await store.days(now, zone, days)
    waiting = await count_steps(store)
    sold = PAID if waiting else TESTS
    this = {"created_at": {"$gte": period.first, "$lte": now}, **sold}
    sums = {"sales": {"$sum": "$total_minor"}, "orders": {"$sum": 1}}
    local = {"date": "$created_at", "format": "%Y-%m-%d", "timezone": zone}
    found = await store.aggregate(
        "orders", [{"$match": this}, {"$group": {"_id": {"$dateToString": local}, **sums}}]
    )
    earlier = await store.aggregate(
        "orders",
        [
            {"$match": {"created_at": {"$gte": period.before, "$lt": period.first}, **sold}},
            {"$group": {"_id": None, **sums}},
        ],
    )
    best = await store.aggregate(
        "orders",
        [
            {"$match": this},
            {"$sort": {"number": -1}},
            {"$unwind": "$items"},
            {
                "$group": {
                    "_id": "$items.product_id",
                    "name": {"$first": "$items.product_name"},
                    "pieces": {"$sum": "$items.quantity"},
                    "sales": {
                        "$sum": {
                            "$subtract": [
                                "$items.line_total_minor",
                                {"$ifNull": ["$items.discount_minor", 0]},
                            ]
                        }
                    },
                }
            },
            {"$sort": {"pieces": -1, "sales": -1, "_id": 1}},
            {"$limit": MOST},
        ],
    )
    latest = await store.find(
        "orders", {"is_test": sold["is_test"]}, sort=[("number", -1)], limit=MOST
    )
    was_online = {"status": {"$in": ["live", "replaced"]}}
    out, low = await running_out(store)
    by_day = {one["_id"]: one for one in found}
    today = date.fromisoformat(period.today)
    dates = [today - timedelta(days=back) for back in range(days - 1, -1, -1)]
    none = {"sales": 0, "orders": 0}
    before = earlier[0] if earlier else none
    return Overview(
        tests=waiting is None,
        published=await store.find_one(DEPLOYMENTS, was_online) is not None,
        currency=latest[0]["currency"] if latest else None,
        days=days,
        sales=Compared(now=sum(one["sales"] for one in found), before=before["sales"]),
        orders=Compared(now=sum(one["orders"] for one in found), before=before["orders"]),
        by_day=[
            Day(day=one, **{name: by_day.get(str(one), none)[name] for name in none})
            for one in dates
        ],
        best_sellers=[
            BestSeller(
                product_id=one["_id"], name=one["name"], pieces=one["pieces"], sales=one["sales"]
            )
            for one in best
        ],
        latest=[
            Latest(
                number=one["number"],
                state=state_of(one),
                step=one.get("step"),
                total_minor=one["total_minor"],
                created_at=one["created_at"],
            )
            for one in latest
        ],
        attention=Attention(
            new_orders=0 if waiting else (await count_states(store)).new,
            waiting=waiting,
            sold_out=out,
            almost_sold_out=low,
        ),
    )


@router.get("")
async def read(
    workspace: Workspace,
    zone: Annotated[str, Query(pattern=r"^[A-Za-z0-9_+/-]{1,64}$")],
    days: Literal["7", "30"] = "7",  # in an address everything is text
) -> Overview:
    """`zone` is the browser's time zone, so that a day begins at the owner's midnight."""
    try:
        return await overview_of(workspace.store, 7 if days == "7" else 30, zone, datetime.now(UTC))
    except UnknownZone:
        raise AppError(
            422,
            "invalid_input",
            "Some details need fixing.",
            "This time zone is not known.",
            fields={"zone": "Use a name such as Africa/Mogadishu."},
        ) from None
