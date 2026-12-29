"""Servers for stores: what the operator allows, and the book of money (010). Only for them."""

from datetime import UTC, datetime
from typing import Annotated, Self

from fastapi import APIRouter, Query, Request
from pydantic import Field, model_validator

from store_builder.agents.schemas import Strict
from store_builder.core.database import HostingData, Record
from store_builder.core.errors import AppError
from store_builder.hosting.limits import grace_days, missing

router = APIRouter(prefix="/servers", tags=["operator"])  # inside of the operator's own
Cents = Annotated[int, Field(ge=1, le=10_000_000)]
SHOWN = ("turn", "at", "what", "amount", "free_after", "reserved_after", "why")


class Allowed(Strict):
    """One size at one place. Both are names of the provider."""

    item_id: Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9._-]+$")]
    data_center_id: Annotated[int, Field(ge=1)]
    template_id: Annotated[int, Field(ge=1)]


class Limits(Strict):
    """Money is in cents. Something that is left out is not decided, and nothing replaces it."""

    share: Annotated[int, Field(ge=1, le=100)] | None = None
    tax: Annotated[int, Field(ge=0, le=50)] | None = None
    highest_price: Cents | None = None  # of one server for one month, with taxes
    highest_month: Cents | None = None  # everything in one calendar month, with taxes
    allowed: Annotated[list[Allowed], Field(max_length=20)] | None = None
    most_places: Annotated[int, Field(ge=1, le=50)] | None = None
    grace_days: Annotated[int, Field(ge=0, le=60)] | None = None

    @model_validator(mode="after")
    def fit(self) -> Self:
        if self.highest_price and self.highest_month and self.highest_price > self.highest_month:
            raise ValueError("One server may not cost more than a whole month.")
        return self


class Switch(Strict):
    on: bool


def data_of(request: Request) -> HostingData:
    found: HostingData = request.app.state.hosting
    return found


async def _view(request: Request, before: int | None = None) -> Record:
    data = data_of(request)
    limits, money = await data.limits(), await data.money()
    entries = await data.entries(before)
    return {
        "provider": request.app.state.settings.hosting_provider,
        "on": bool(limits.get("on")),
        "missing": missing(limits),
        "limits": {name: limits.get(name) for name in Limits.model_fields}
        | {"grace_days": grace_days(limits)},
        "money": {"free": money["free"], "reserved": money["reserved"]},
        "entries": [{name: one[name] for name in SHOWN if name in one} for one in entries],
    }


@router.get("")
async def read(request: Request, before: Annotated[int | None, Query(ge=1)] = None) -> Record:
    return await _view(request, before)


@router.put("/limits")
async def set_limits(body: Limits, request: Request) -> Record:
    await data_of(request).set_limits(body.model_dump(), datetime.now(UTC))
    await request.app.state.access.note("hosting_limits_changed")
    return await _view(request)


@router.put("/switch")
async def switch(body: Switch, request: Request) -> Record:
    """Off is always possible, at once, and also for what waits."""
    if body.on and request.app.state.settings.hosting_provider == "off":
        raise AppError(
            409,
            "hosting_off",
            "No hosting provider is connected.",
            "Set HOSTING_PROVIDER on your server first.",
        )
    if gone := await data_of(request).switch(body.on, datetime.now(UTC)):
        raise AppError(
            409,
            "decisions_missing",
            "Some of your decisions are missing, so nothing can be bought.",
            f"Decide these first: {', '.join(gone)}.",
            work_saved=True,
        )
    await request.app.state.access.note("hosting_on" if body.on else "hosting_off")
    return await _view(request)
