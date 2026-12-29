"""Servers for stores: what the operator allows, and the book of money (010). Only for them."""

from datetime import UTC, datetime, timedelta
from ipaddress import AddressValueError, IPv4Address
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request
from pydantic import Field, StrictInt, StringConstraints, field_validator, model_validator

from store_builder.agents.schemas import Strict
from store_builder.core.database import HostingData, OrderData, Record, ServerData
from store_builder.core.errors import AppError
from store_builder.hosting.capacity import GB, MOST_PLACES, places_of
from store_builder.hosting.limits import grace_days, missing
from store_builder.hosting.script import PORT, VERSION, script_for
from store_builder.sandbox.door import DoorClosed, secrets_of

router = APIRouter(prefix="/servers", tags=["operator"])  # inside of the operator's own
Cents = Annotated[int, Field(ge=1, le=10_000_000)]
SHOWN = ("turn", "at", "what", "amount", "free_after", "reserved_after", "why", "by")
SERVER = ("name", "address", "state", "trouble", "used", "most", "monthly", "paid_until", "seen_at")
LOOK = ("memory", "disk", "load")
ORDER = ("kind", "state", "price", "needed", "total", "why", "created_at", "approved_by",
         "approved_at")  # fmt: skip
ServerId = Literal["main"] | UUID
# What the operator can do about an order in each state.
CAN = {"waits": ["approve", "end"], "unclear": ["found", "end"], "needs_owner": ["again"]}
SAID_NO = "You said no."


def can_of(order: Record) -> list[str]:
    """A renewal has no new server that could be named."""
    all_of = CAN.get(order["state"], [])
    return [one for one in all_of if order["kind"] == "buy" or one != "found"]


NOTHING = "You said that nothing was bought."
DAY = timedelta(days=1)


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


class Yes(Strict):
    needed: StrictInt = Field(ge=1)  # exactly the amount that was read


class Found(Strict):
    provider_id: Annotated[int, Field(ge=1, le=10**12)]


class Entry(Strict):
    id: UUID  # made by the page, so that pressing twice is one entry
    amount: Cents
    why: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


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


def servers_of(request: Request) -> ServerData:
    found: ServerData = request.app.state.servers
    return found


async def _view(request: Request, before: int | None = None) -> Record:
    data = data_of(request)
    month = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    limits, money = await data.limits(), await data.sums(month)
    returned = await data.given_back()
    entries, listed = await data.entries(before), await servers_of(request).listed()
    # Each server that was not ended is still paid for, also one that is broken.
    each_month = sum(one.get("monthly", 0) for one in listed if one["state"] != "ended")
    this_month = money.pop("this_month")
    return {
        "provider": request.app.state.settings.hosting_provider,
        "on": bool(limits.get("on")),
        "missing": missing(limits),
        "limits": {name: limits.get(name) for name in Limits.model_fields}
        | {"grace_days": grace_days(limits)},
        "servers": [
            {"id": one["_id"]}
            | {name: one.get(name) for name in SERVER}
            | {name: one["look"].get(name) for name in LOOK}
            for one in listed
        ],
        "money": money,
        "costs": {"each_month": each_month, "this_month": this_month},
        "orders": [
            {"id": one["_id"], "can": can_of(one)} | {name: one.get(name) for name in ORDER}
            for one in await data.orders()
        ],
        "unpaid": await request.app.state.plans.unpaid(datetime.now(UTC)),
        "waiting": [
            {name: one[name] for name in ("email", "at", "paid")} for one in await data.waiting()
        ],
        "entries": [
            {name: one[name] for name in SHOWN if name in one}
            | {"can_give_back": one["what"] == "in" and one.get("payment_id") not in returned}
            for one in entries
        ],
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
    most = places_of(memory_mb, limits.get("most_places") or MOST_PLACES)
    address = f"{body.address}:{PORT}"
    added = await servers_of(request).add(body.name, address, memory_mb, most, datetime.now(UTC))
    if added is None:
        raise AppError(
            409, "server_in_use", "This server was added before.", "There is nothing more to do."
        )
    # While the secret is changed, a new server gets the new one.
    secret = secrets_of(settings.hosting_secret.get_secret_value(), str(added["_id"]))[0]
    script = script_for(secret=secret, main=main, version=settings.hosting_version, most=most)
    await request.app.state.access.note("server_added", reason=body.name)
    return {"id": added["_id"], "state": added["state"], "places": most, "script": script}


@router.post("/money")
async def add_money(body: Entry, request: Request) -> Record:
    """The entry itself is the record of who, when, and why (FR-925)."""
    key = f"by_hand:{body.id}"
    await data_of(request).change(
        datetime.now(UTC),
        key,
        lambda book: book.earn(body.amount, key, by_hand=True, by="operator", why=body.why),
    )
    return await _view(request)


@router.post("/money/{turn}/back")
async def give_back(turn: Annotated[int, Path(ge=1)], request: Request) -> Record:
    """A plan payment that the operator has given back by themselves. Only the book changes."""
    if not await data_of(request).give_back(turn, datetime.now(UTC)):
        raise AppError(409, "no_payment", "This entry is no payment.", "Load the page again.")
    return await _view(request)


async def _turn(
    request: Request, server_id: ServerId, state: Literal["ready", "draining"], note: str
) -> Record:
    done = await servers_of(request).turn(server_id, state)
    if done == "missing":
        raise AppError(404, "server_not_found", "There is no such server.", "Open the page again.")
    if done == "refused":
        raise AppError(
            409,
            "not_possible_now",
            "This server is not in use, so this cannot be changed.",
            "A new server is used by itself as soon as its test page works.",
        )
    if done == "changed":
        await request.app.state.access.note(note, reason=str(server_id))
    return await _view(request)


# Orders. They come before the addresses with a server in them.


def orders_of(request: Request) -> OrderData:
    found: OrderData = request.app.state.orders
    return found


def _not_now() -> AppError:
    return AppError(
        409,
        "not_possible_now",
        "This order has changed in the meantime.",
        "Load the page again, and look at it once more.",
    )


REFUSED: dict[str, tuple[str, str, str]] = {
    "off": ("buying_off", "Buying is switched off.", "Switch it on first."),
    "undecided": ("decisions_missing", "One of your decisions is missing.", "Decide it first."),
    "changed": ("order_changed", "The amount has changed.", "Load the page again."),
    "not_covered": (
        "not_covered",
        "There is not enough money for it any more.",
        "It can be allowed as soon as the money is there.",
    ),
    "book_wrong": (
        "book_wrong",
        "The book of money does not add up, so nothing is bought.",
        "Ask whoever builds Store Builder to look at it.",
    ),
}


async def _done(request: Request, order_id: UUID, what: str) -> Record:
    await request.app.state.access.note(f"server_order_{what}", reason=str(order_id))
    return await _view(request)


@router.post("/orders/{order_id}/approve")
async def approve(order_id: UUID, body: Yes, request: Request) -> Record:
    """A yes to one order and one amount (FR-929)."""
    done = await orders_of(request).approve(order_id, body.needed, "operator", datetime.now(UTC))
    if done.result == "refused":
        if done.why[0] in REFUSED:
            raise AppError(409, *REFUSED[done.why[0]])
        raise _not_now()
    return await _done(request, order_id, "approve")


@router.post("/orders/{order_id}/end")
async def end(order_id: UUID, request: Request) -> Record:
    """ "No", or "nothing was bought". Only the operator can know that, from their account."""
    orders, now = orders_of(request), datetime.now(UTC)
    order = await orders.one(order_id)
    if order is None or "end" not in can_of(order):
        raise _not_now()
    no = order["state"] == "waits"
    # After a no, they are not asked again for a day. If nothing was bought, the need goes on.
    ended = await orders.give_up(
        order, "ended", SAID_NO if no else NOTHING, now, DAY if no else timedelta(0)
    )
    if not ended:
        raise _not_now()
    return await _done(request, order_id, "end")


@router.post("/orders/{order_id}/found")
async def found(order_id: UUID, body: Found, request: Request) -> Record:
    """ "This is the server". The worker asks the provider about it."""
    named = await orders_of(request).named(order_id, body.provider_id, datetime.now(UTC))
    if named == "refused":
        raise _not_now()
    if named == "known":
        raise AppError(
            409,
            "server_known",
            "This server was there before the order.",
            "Look for the newest one in your account at the provider.",
        )
    return await _done(request, order_id, "found")


@router.post("/orders/{order_id}/again")
async def again(order_id: UUID, request: Request) -> Record:
    """Its setup is tried anew, on the same server."""
    if not await orders_of(request).again(order_id, datetime.now(UTC)):
        raise _not_now()
    return await _done(request, order_id, "again")


@router.post("/{server_id}/drain")
async def drain(server_id: ServerId, request: Request) -> Record:
    """No new stores. Those that are there stay."""
    return await _turn(request, server_id, "draining", "server_drained")


@router.post("/{server_id}/use")
async def use(server_id: ServerId, request: Request) -> Record:
    return await _turn(request, server_id, "ready", "server_used")
