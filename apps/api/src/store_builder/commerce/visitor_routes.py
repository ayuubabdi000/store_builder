"""How many people looked at a store, for its owner (006, FR-518)."""

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter

from store_builder.agents.schemas import Strict
from store_builder.core.database import StoreData
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/visitors", tags=["overview"])
MOST = 5  # products that are named
STAGES = ("visitors", "looked", "carts", "orders")


class VisitDay(Strict):
    day: date
    visitors: int  # everybody once
    looked: int  # who opened a product
    carts: int  # who put something into the cart
    orders: int  # who ordered


class Opened(Strict):
    name: str
    visitors: int


class VisitorsView(Strict):
    days: int
    visitors: int
    looked: int
    carts: int
    orders: int
    by_day: list[VisitDay]
    opened: list[Opened]  # the products that most people opened


@router.get("")
async def read(workspace: Workspace, days: Literal["7", "30", "90"] = "7") -> VisitorsView:
    return await visitors_of(workspace.store, int(days), datetime.now(UTC).date())


async def visitors_of(store: StoreData, count: int, today: date) -> VisitorsView:
    """In universal time, because the counting forgets everybody at one midnight for all stores."""
    dates = [today - timedelta(days=back) for back in range(count - 1, -1, -1)]
    found = await store.find(
        "visit_days", {"day": {"$gte": str(dates[0]), "$lte": str(today)}}, limit=100
    )
    by_day = {one["day"]: one for one in found}
    opened: Counter[str] = Counter()
    for one in found:
        opened.update(one.get("products", {}))
    best = opened.most_common(MOST * 4)  # some of them may be gone
    products = await store.find("products", {"slug": {"$in": [slug for slug, _ in best]}})
    names = {one["slug"]: one["name"] for one in products}
    shown = [
        VisitDay(day=one, **{name: by_day.get(str(one), {}).get(name, 0) for name in STAGES})
        for one in dates
    ]
    return VisitorsView(
        days=count,
        **{name: sum(getattr(one, name) for one in shown) for name in STAGES},
        by_day=shown,
        opened=[Opened(name=names[s], visitors=n) for s, n in best if s in names][:MOST],
    )
