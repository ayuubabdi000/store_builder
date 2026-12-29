"""Servers for stores: what the operator allows, and the book of money (010). Only for them."""

from datetime import UTC, datetime
from ipaddress import AddressValueError, IPv4Address
from typing import Annotated, Self

from fastapi import APIRouter, Query, Request
from pydantic import Field, field_validator, model_validator

from store_builder.agents.schemas import Strict
from store_builder.core.database import HostingData, Record, ServerData
from store_builder.core.errors import AppError
from store_builder.hosting.capacity import GB, places_of
from store_builder.hosting.limits import grace_days, missing
from store_builder.hosting.script import PORT, VERSION, script_for
from store_builder.sandbox.door import DoorClosed, secrets_of

router = APIRouter(prefix="/servers", tags=["operator"])  # inside of the operator's own
Cents = Annotated[int, Field(ge=1, le=10_000_000)]
MOST = 50  # places on one server, while the operator has not set a limit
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


class ByHand(Strict):
    """A server that the operator has bought."""

    name: Annotated[str, Field(min_length=1, max_length=80)]
    address: IPv4Address
    memory_gb: Annotated[int, Field(ge=3, le=1_024)]  # as it was sold. Less has no place.

    @field_validator("address")
    @classmethod
    def is_a_server(cls, address: IPv4Address) -> IPv4Address:
        if address.is_loopback or address.is_unspecified or address.is_multicast:
            raise ValueError("This is not the address of a server.")
        return address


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


def _needed(setting: str, why: str) -> AppError:
    return AppError(
        409,
        "hosting_settings_missing",
        "A setting for other servers is missing.",
        f"Set {setting} on your server first. {why}",
    )


@router.post("", status_code=201)
async def add(body: ByHand, request: Request) -> Record:
    """The answer holds the secret of this one server. It is neither saved nor logged."""
    settings = request.app.state.settings
    try:
        main = IPv4Address(settings.hosting_address)
    except AddressValueError:
        why = "It is the IP address of your main server."
        raise _needed("HOSTING_ADDRESS", why) from None
    if not VERSION.fullmatch(settings.hosting_version):
        raise _needed("HOSTING_VERSION", "It is the version of the finished programs.")
    try:
        secrets_of(settings.hosting_secret.get_secret_value(), "")
    except DoorClosed:
        raise _needed("HOSTING_SECRET", "It needs at least 32 characters.") from None
    if body.address == main:
        raise AppError(
            409, "main_server", "This is your main server.", "Enter the address of the other one."
        )
    limits = await data_of(request).limits()
    memory_mb = body.memory_gb * GB
    most = places_of(memory_mb, limits.get("most_places") or MOST)
    servers: ServerData = request.app.state.servers
    address = f"{body.address}:{PORT}"
    added = await servers.add(body.name, address, memory_mb, most, datetime.now(UTC))
    if added is None:
        raise AppError(
            409, "server_in_use", "This server was added before.", "There is nothing more to do."
        )
    # While the secret is changed, a new server gets the new one.
    secret = secrets_of(settings.hosting_secret.get_secret_value(), str(added["_id"]))[0]
    script = script_for(secret=secret, main=main, version=settings.hosting_version, most=most)
    await request.app.state.access.note("server_added", reason=body.name)
    return {"id": added["_id"], "state": added["state"], "places": most, "script": script}
