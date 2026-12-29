"""What AI work costs the operator, and what it brings in (008, FR-713). Nobody else sees it."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.core.database import CostData, CreditData, Record
from store_builder.credits.costs import CREDIT, MILLION
from store_builder.credits.offer import Pack
from store_builder.credits.prices import FIRST, FREE
from store_builder.usage.limits import month_of, next_month

router = APIRouter(tags=["operator"])  # inside of the operator's own, behind its gate
Charged = Annotated[int, Field(ge=0, le=1_000 * MILLION)]
SHOWN = ("input", "output", "search", "picture")


class ProviderCosts(Strict):
    """In millionths of a dollar: a million tokens read, or written, one search, one picture."""

    input: Charged
    output: Charged
    search: Charged
    picture: Charged


def data_of(request: Request) -> CostData:
    found: CostData = request.app.state.costs
    return found


async def _charged(request: Request) -> Record | None:
    found = await data_of(request).provider(datetime.now(UTC))
    return {name: found[name] for name in (*SHOWN, "begins")} if found else None


@router.get("/provider-costs")
async def provider_costs(request: Request) -> Record | None:
    return await _charged(request)


@router.put("/provider-costs")
async def set_provider_costs(body: ProviderCosts, request: Request) -> Record | None:
    """Counts from now. Months that are over stay as they were."""
    await data_of(request).set_provider(body.model_dump(), datetime.now(UTC))
    await request.app.state.access.note("provider_costs_changed")
    return await _charged(request)


class Selling(Strict):
    pack: Pack | None  # None: no extra credits are sold


@router.get("/credits")
async def selling(request: Request) -> Record:
    credits: CreditData = request.app.state.credits
    return {"pack": await credits.pack()}


@router.put("/credits")
async def set_selling(body: Selling, request: Request) -> Record:
    """Counts for the next purchase. A page for paying that is open keeps what was agreed."""
    credits: CreditData = request.app.state.credits
    await credits.set_pack(body.pack.model_dump() if body.pack else None)
    await request.app.state.access.note("credit_pack_changed")
    return await selling(request)


@router.get("/earnings")
async def earnings(
    request: Request,
    month: Annotated[str | None, Query(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")] = None,
) -> Record:
    """One month: each kind of work, and everything together."""
    month = month or month_of(datetime.now(UTC))
    begins = datetime(int(month[:4]), int(month[5:]), 1, tzinfo=UTC)
    data = data_of(request)
    parts = await data.month(month)
    money = await data.money(begins, next_month(begins))
    kinds = [
        _kind(name, [one for one in parts if one["_id"]["kind"] == name])
        for name in sorted({one["_id"]["kind"] for one in parts})
    ]
    kinds = [one for one in kinds if one["price"] or one["cost"] or one["text"]]
    cost = sum(one["cost"] for one in kinds)
    return {
        "month": month,
        "provider": await _charged(request),
        "kinds": sorted(kinds, key=lambda one: (-one["cost"], one["kind"])),
        "cost": cost,
        "brings": sum(one["brings"] for one in kinds),
        "without_cost": sum(one["without_cost"] for one in kinds),
        "money": [{"currency": name, "minor": money[name]} for name in sorted(money)],
        # Before the server and taxes. In another currency, the operator has to calculate.
        "left": money.get("USD", 0) * MILLION // 100 - cost,
    }


def _kind(name: str, parts: list[Record]) -> Record:
    def add(field: str, only: str | None = None) -> int:
        return sum(one[field] for one in parts if only in (None, one["_id"]["ended"]))

    count = add("count")
    known = count - add("without_cost")
    dearest = [one["highest"] for one in parts if one["highest"] is not None]
    cost, text = add("cost"), add("input") + add("output")
    return {
        "kind": name,
        "price": 0 if name in FREE else FIRST.get(name, 0),
        "count": count,
        "failed": add("count", "failed"),
        "cost": cost,
        "failed_cost": add("cost", "failed"),
        "average": (cost + known // 2) // known if known else None,
        "highest": max(dearest, default=None),
        "without_cost": count - known,
        "text": text,
        "average_text": (text + count // 2) // count,
        "most_text": max(one["most_text"] for one in parts),
        "searches": add("searches"),
        "pictures": add("pictures"),
        "credits": add("credits"),
        "brings": add("credits") * CREDIT,
    }
