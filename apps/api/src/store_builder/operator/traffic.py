"""Power of stores, for the operator: how much "reserved" is, who is busy, and servers for one
store alone (015, FR-1415, FR-1420, FR-1422)."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import Field, StringConstraints

from store_builder.agents.schemas import Strict
from store_builder.core.database import (
    AccessData,
    PlaceData,
    Record,
    RequestData,
    ServerData,
)
from store_builder.core.errors import AppError
from store_builder.hosting.capacity import MOST_COPIES
from store_builder.sandbox.provider import MOST_SHOPS

router = APIRouter(tags=["operator"])  # inside of the operator's own, behind its gate
HOUR = timedelta(hours=1)
BUSIEST = 5
Why = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class Copies(Strict):
    copies: Annotated[int, Field(ge=2, le=MOST_COPIES)]


class Offer(Strict):
    price_minor: Annotated[int, Field(ge=1, le=100_000_000)]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
    months: Annotated[int, Field(ge=1, le=12)]


class Refusal(Strict):
    why: Why


class Payment(Strict):
    decision: Literal["confirmed", "refused"]
    why: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


class Gift(Strict):
    server_id: UUID


async def _view(request: Request) -> Record:
    state, now = request.app.state, datetime.now(UTC)
    places: PlaceData = state.places
    servers: ServerData = state.servers
    access: AccessData = state.access
    requests: RequestData = state.server_requests
    power = await places.power(now)
    busiest = (await servers.busiest(now - HOUR))[:BUSIEST]
    return {
        "copies": power.copies,
        "sold": await places.reserved_sold(now),
        "waiting": sum(power.owed.values()),  # paid for, and not chosen or not there yet
        "reserved": [await access.store_seen_by_operator(one) for one in power.stores],
        "last_line": await servers.last_line(),
        "busiest": [
            {
                "name": await access.store_seen_by_operator(one["_id"]),
                "reserved": one["_id"] in power.stores,
            }
            | {name: one[name] for name in ("pages", "kept", "made_ms", "waited")}
            for one in busiest
        ],
        "asked": await access.who_asked_for_power(),
        "servers": [
            {"id": one["_id"], "store": await access.store_seen_by_operator(one["only_for"])}
            for one in await servers.listed()
            if "only_for" in one
        ],
        "requests": await requests.listed(),
    }


@router.get("/traffic")
async def read(request: Request) -> Record:
    return await _view(request)


@router.put("/traffic")
async def set_copies(body: Copies, request: Request) -> Record:
    """How much power "reserved" is, for everybody at once. Nothing is sold before this."""
    places: PlaceData = request.app.state.places
    if not await places.set_copies(body.copies, datetime.now(UTC), MOST_SHOPS):
        raise AppError(
            409,
            "too_many",
            "What you have sold would not fit any more.",
            "Choose fewer copies, or add a server first.",
            work_saved=True,
        )
    await request.app.state.access.note("copies_changed", reason=str(body.copies))
    return await _view(request)


def _not_now(text: str = "Load the page again, and look at it once more.") -> AppError:
    return AppError(
        409, "not_possible_now", "This request has changed, or this does not fit to it.", text
    )


async def _done(request: Request, one: Record | None, what: str, mail: str = "") -> Record:
    """Into the record that nobody can change, and to the owner."""
    if one is None:
        raise _not_now()
    access: AccessData = request.app.state.access
    await access.note(f"own_server_{what}", on_store=one["store_id"])
    if mail and request.app.state.settings.mail_provider != "off":
        await access.tell_owner_of(mail, one["store_id"])
    return await _view(request)


def _requests(request: Request) -> RequestData:
    found: RequestData = request.app.state.server_requests
    return found


@router.post("/server-requests/{request_id}/offer")
async def offer(request_id: UUID, body: Offer, request: Request) -> Record:
    done = await _requests(request).offer(request_id, body.model_dump(), datetime.now(UTC))
    return await _done(request, done, "offered", "server_offer")


@router.post("/server-requests/{request_id}/refuse")
async def refuse(request_id: UUID, body: Refusal, request: Request) -> Record:
    done = await _requests(request).refuse(request_id, body.why, datetime.now(UTC))
    return await _done(request, done, "refused", "server_offer")


@router.post("/server-requests/{request_id}/payment")
async def payment(request_id: UUID, body: Payment, request: Request) -> Record:
    """Only the operator can see whether the money is there."""
    now = datetime.now(UTC)
    if body.decision == "confirmed":
        done = await _requests(request).paid(request_id, now)
        return await _done(request, done, "paid", "plan_confirmed")
    if len(body.why) < 3:
        raise _not_now("Say why, because the owner reads it.")
    done = await _requests(request).not_paid(request_id, body.why, now)
    return await _done(request, done, "not_paid", "plan_refused")


@router.post("/server-requests/{request_id}/give")
async def give(request_id: UUID, body: Gift, request: Request) -> Record:
    """An empty server, or the one that this store has already. Only after the payment (FR-1420)."""
    done = await _requests(request).give(request_id, body.server_id, datetime.now(UTC))
    return await _done(request, done, "given", "server_given")
