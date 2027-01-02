"""What everybody can read before paying: all prices, and an example store (008, FR-716).

It says nothing about costs, and nothing about any owner. The example is a store of the operator.
"""

from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Request

from store_builder.agents.schemas import Strict
from store_builder.core.config import Settings
from store_builder.core.database import CreditData, PlanData, Record
from store_builder.core.errors import not_found
from store_builder.credits.offer import Pack
from store_builder.credits.routes import NextPrices, next_prices
from store_builder.hosting.room import Rooms

router = APIRouter(tags=["prices"])


class PlanOffer(Strict):
    name: str
    price_minor: int
    currency: str
    months: int
    credits: int  # for each month
    stores: int
    online: int
    reserved: int  # stores with reserved power (015)
    reserved_room: Literal["yes", "not_yet"] | None


class Example(Strict):
    name: str
    url: str
    idea: str  # what the operator wrote, and what the store was made from
    category: str
    customers: str


class OpenPrices(Strict):
    begins: datetime
    plans: list[PlanOffer]
    pack: Pack | None
    work: dict[str, int]
    next_prices: NextPrices | None
    example: Example | None


async def _plan(request: Request, one: Record, now: datetime) -> PlanOffer:
    same = ("name", "price_minor", "currency", "months", "credits")
    limits = {name: one["limits"][name] for name in ("stores", "online")}
    room: Literal["yes", "not_yet"] | None = None
    if reserved := one.get("reserved", 0):
        state = request.app.state
        rooms = Rooms(state.places, state.hosting, state.orders, state.settings)
        room = "yes" if await rooms.for_power(None, None, one, now) else "not_yet"
    return PlanOffer(
        **{name: one[name] for name in same}, **limits, reserved=reserved, reserved_room=room
    )


def _example(settings: Settings, found: Record | None) -> Example | None:
    if found is None:
        return None
    shops, brief = urlsplit(settings.shops_origin), found["brief"]
    return Example(
        name=found["name"],
        url=f"{shops.scheme}://{found['public_name']}.{shops.netloc}",
        idea=brief.get("description", ""),
        category=brief.get("category", ""),
        customers=brief.get("target_customers", ""),
    )


@router.get("/example")
async def example(request: Request) -> Example:
    """For the front page, as soon as the operator has chosen a store. It needs no prices."""
    credits: CreditData = request.app.state.credits
    found = _example(request.app.state.settings, await credits.shown_example())
    if found is None:
        raise not_found()
    return found


@router.get("/prices")
async def prices(request: Request) -> OpenPrices:
    """Not there before the operator has chosen a day, because until then nothing is sold."""
    credits: CreditData = request.app.state.credits
    plans: PlanData = request.app.state.plans
    now = datetime.now(UTC)
    begins = await credits.begins()
    if begins is None:
        raise not_found()
    pack = await credits.pack()
    offered = [one for one in await plans.plans() if one["state"] == "offered"]
    return OpenPrices(
        begins=begins,
        plans=[await _plan(request, one, now) for one in offered if one.get("credits")],
        pack=Pack(**pack) if pack else None,
        work=await credits.price_list(now),
        next_prices=await next_prices(credits, now),
        example=_example(request.app.state.settings, await credits.shown_example()),
    )
