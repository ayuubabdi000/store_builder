"""How far a store is: the entries of its two menus (FR-105, FR-106).

Calculated for each request from the same records that the pages use. The rules are in
specs/002-workspace-redesign/data-model.md.
"""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Request

from store_builder.agents.edit_steps import CHANGES
from store_builder.agents.schemas import Strict
from store_builder.commerce.brand import latest_brand
from store_builder.commerce.order_routes import count_steps
from store_builder.commerce.order_states import in_state
from store_builder.commerce.products import view_catalog
from store_builder.commerce.provisioning import approvals_needed, offers_update
from store_builder.commerce.selling import ways
from store_builder.commerce.stock import running_out
from store_builder.core.database import CreditData, Record, StoreData
from store_builder.deployments.service import DEPLOYMENTS
from store_builder.images.storage import IMAGES
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/steps", tags=["steps"])

StepId = Literal[
    "brief",
    "plan",
    "brand",
    "products",
    "pictures",
    "store",
    "change",
    "publish",
    "orders",
    "stock",
    "selling",
]
State = Literal["done", "waiting", "open", "locked"]


class Step(Strict):
    id: StepId
    state: State  # waiting: the owner has something to do. locked: not possible yet.
    count: int | None = None


class StepsView(Strict):
    name: str
    steps: list[Step]


@router.get("")
async def read(workspace: Workspace, request: Request) -> StepsView:
    store = workspace.store
    credits: CreditData = request.app.state.credits
    # Once credits are on, products by hand do not need a plan by the AI (008, US2).
    by_hand = await credits.prices(datetime.now(UTC)) is not None
    brand = await latest_brand(store)
    out, _ = await running_out(store)
    own = (await store.about()).get("way") == "own"
    return StepsView(
        name=brand["name"] if brand else workspace.record["name"],
        steps=[
            *await _plans(store, brand, by_hand or own, own),
            *await _store(store),
            Step(id="stock", state=_waiting(out > 0, "open"), count=out or None),
            *([await _selling(store)] if own else []),
        ],
    )


def _waiting(waiting: bool, otherwise: State = "done") -> State:
    return "waiting" if waiting else otherwise


async def _plans(store: StoreData, brand: Record | None, by_hand: bool, own: bool) -> list[Step]:
    """The steps before there is a store."""
    brief = await store.find_one("briefs", {}) or {}
    submitted = bool(brief.get("submitted_at"))
    confirmed = bool(brief.get("summary_confirmed_at"))
    catalog = await view_catalog(store, None)  # only the numbers of products are used
    drafts = await _count(store, IMAGES, {"status": "draft"})

    plan: State = _waiting(not confirmed)
    if not submitted and not brief.get("summary"):
        plan = "open" if own else "locked"  # whoever sells already needs none, but can have one
    look: State = _waiting(brand is None or brand["status"] != "approved")
    if not confirmed and brand is None and not own:
        look = "locked"
    products: State = _waiting(not catalog.approved)
    if not confirmed and not catalog.products:
        products = "open" if by_hand else "locked"
    photos = await store.find_one("photo_drafts", {}) is not None
    if (own and (photos or not catalog.approved)) or (photos and confirmed):
        products = "waiting"  # photos without a name or price, or nothing to sell yet
    pictures: State = _waiting(drafts > 0, "open") if brand else "locked"
    return [
        Step(id="brief", state=_waiting(not submitted)),
        Step(id="plan", state=plan),
        Step(id="brand", state=look),
        Step(id="products", state=products, count=len(catalog.questions) or None),
        Step(id="pictures", state=pictures, count=drafts or None),
    ]


async def _selling(store: StoreData) -> Step:
    """Only in the menu of owners who sell already. It can be done later, so nothing waits (012)."""
    selling = await ways(store)
    complete = selling["methods"] and (selling["areas"] or selling["collect"]["on"])
    return Step(id="selling", state="done" if complete else "open")


async def _store(store: StoreData) -> list[Step]:
    """The steps that need a store."""
    version = (await store.about()).get("current_version_id")
    if version is None:
        locked = bool(await approvals_needed(store))
        return [
            Step(id="store", state="locked" if locked else "waiting"),
            Step(id="change", state="locked"),
            Step(id="publish", state="locked"),
            Step(id="orders", state="locked"),
        ]
    # A change to an earlier version can no longer be accepted, so nobody has to decide about it.
    ready = await _count(store, CHANGES, {"status": "ready", "base_version_id": version})
    live = await store.find_one(DEPLOYMENTS, {"status": "live"})
    published = await store.find_one(DEPLOYMENTS, {"status": {"$in": ["live", "replaced"]}})
    new = await _orders_waiting(store) if published else 0
    return [
        Step(id="store", state=_waiting(await offers_update(store))),
        Step(id="change", state=_waiting(ready > 0, "open"), count=ready or None),
        Step(id="publish", state=_waiting(live is None or live["version_id"] != version)),
        Step(
            id="orders",
            state=_waiting(new > 0, "open") if published else "locked",
            count=new or None,
        ),
    ]


async def _orders_waiting(store: StoreData) -> int:
    """Payments, orders, money to return, and requests for help, or new tests."""
    waiting = await count_steps(store)
    if waiting:
        return waiting.to_check + waiting.to_deliver + waiting.to_return + waiting.requests
    return await _count(store, "orders", in_state("new"))


async def _count(store: StoreData, collection: str, query: Record) -> int:
    found = await store.aggregate(collection, [{"$match": query}, {"$count": "total"}])
    return int(found[0]["total"]) if found else 0
