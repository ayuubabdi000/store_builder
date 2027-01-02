"""Reserved power and an own store server, for the owner (015, Stories 4 and 5).

Visitors are never limited. The owner chooses which store always has its own power, and can ask for
a server that no other store uses. Nothing here changes a store's address, design, or orders.
"""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.accounts.plans import reference_of
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.core.database import (
    AccessData,
    LimitReached,
    PlaceData,
    PlanData,
    RequestData,
)
from store_builder.core.errors import AppError
from store_builder.hosting.capacity import reserved_in
from store_builder.hosting.room import TELLS_AGAIN
from store_builder.workspaces.access import Workspace

router = APIRouter(tags=["power"])
STAYS = timedelta(days=1)  # so long a store keeps the power that it was given
Kind = Literal["shared", "waits", "reserved", "own"]


class OwnServer(Strict):
    """A request for a server that only this store uses."""

    state: Literal["asked", "offered", "paid", "given", "refused", "ended"]
    created_at: datetime
    price_minor: int | None = None
    currency: str | None = None
    months: int | None = None
    reference: str | None = None  # of the payment, as the owner has typed it
    until: datetime | None = None
    why: str | None = None  # the operator's own words


class StorePower(Strict):
    workspace_id: UUID
    name: str
    online: bool
    power: Kind
    chosen: bool  # for reserved power
    fixed_until: datetime | None = None  # it can be taken back after this
    server: OwnServer | None = None  # the newest request


class PowerView(Strict):
    possible: bool  # only on our own servers
    reserved: int  # how many stores may have it, by the plan that runs
    how_to_pay: str | None
    stores: list[StorePower]


class Choice(Strict):
    reserved: bool


class Paid(Strict):
    reference: str = Field(min_length=1, max_length=200)


async def _view(request: Request, account_id: UUID) -> PowerView:
    state, now = request.app.state, datetime.now(UTC)
    plans: PlanData = state.plans
    places: PlaceData = state.places
    requests: RequestData = state.server_requests
    plan = await plans.of(account_id)
    runs = plan is not None and not plan["stopped"]
    power = await places.power(now)
    found = []
    for store in await places.stores_of(account_id):
        place, since = store["place"], store.get("reserved_at")
        newest = await requests.newest(store["_id"])
        given = newest["until"] if newest and newest["state"] == "given" else None
        size = place.get("size", 1) if place else 0
        kind: Kind = "shared"
        if given and place and place["server_id"] == (newest or {}).get("server_id"):
            kind = "own"
        elif store["_id"] in power.stores:
            kind = "reserved" if size >= (power.copies or 0) else "waits"
        fixed = since + STAYS if since else None
        found.append(
            StorePower(
                workspace_id=store["workspace_id"],
                name=store["name"],
                online=place is not None,
                power=kind,
                chosen=since is not None,
                fixed_until=fixed if fixed and fixed > now else None,
                server=OwnServer(**{k: newest[k] for k in OwnServer.model_fields if k in newest})
                if newest
                else None,
            )
        )
    return PowerView(
        possible=state.settings.deployment_provider == "server",
        reserved=reserved_in(plan, now) if plan and runs else 0,
        how_to_pay=await plans.how_to_pay(),
        stores=found,
    )


@router.get("/account/power")
async def read(user: CurrentUser, request: Request) -> PowerView:
    return await _view(request, user.id)


@router.post("/account/power/ask")
async def ask(user: CurrentUser, request: Request) -> PowerView:
    """Reserved power is not available yet, and somebody wants it. The operator reads it."""
    access: AccessData = request.app.state.access
    now = datetime.now(UTC)
    settings = request.app.state.settings
    if await access.asks_for_power(user.id, now, now - TELLS_AGAIN):
        if settings.mail_provider != "off":
            await access.tell_operator("power_asked", settings.operator_account.strip().lower())
    return await _view(request, user.id)


@router.put("/workspaces/{workspace_id}/power")
async def choose(
    body: Choice, workspace: Workspace, user: CurrentUser, request: Request
) -> PowerView:
    """Gives this store the reserved power, or takes it back. It gets it within minutes, without
    being offline. If there is no room at this moment, it waits, and nothing is lost."""
    places: PlaceData = request.app.state.places
    now = datetime.now(UTC)
    try:
        done = await places.choose(workspace.store.store_id, user.id, body.reserved, now, STAYS)
    except LimitReached:
        raise AppError(
            409,
            "none_left",
            "Your plan has no reserved power left for this store.",
            "Take it back from another store first, or choose another plan.",
            work_saved=True,
        ) from None
    if not done:
        raise AppError(
            409,
            "once_a_day",
            "This can be changed once a day.",
            "Try again tomorrow.",
            work_saved=True,
        )
    return await _view(request, user.id)


def _requests(request: Request) -> RequestData:
    found: RequestData = request.app.state.server_requests
    return found


@router.post("/workspaces/{workspace_id}/own-server", status_code=201)
async def ask_for_server(workspace: Workspace, user: CurrentUser, request: Request) -> PowerView:
    """Only a wish. It costs nothing until the owner has read a price and paid it."""
    if request.app.state.settings.deployment_provider != "server":
        raise AppError(409, "not_possible_now", "This is not possible here.", "Ask the operator.")
    if await _requests(request).ask(workspace.store.store_id, datetime.now(UTC)):
        settings = request.app.state.settings
        if settings.mail_provider != "off":
            access: AccessData = request.app.state.access
            await access.tell_operator("server_asked", settings.operator_account.strip().lower())
    return await _view(request, user.id)


@router.post("/workspaces/{workspace_id}/own-server/payment")
async def paid(body: Paid, workspace: Workspace, user: CurrentUser, request: Request) -> PowerView:
    """The owner says that they have paid. It counts once the operator has seen the money."""
    reference = reference_of(body.reference)
    if not await _requests(request).says_paid(
        workspace.store.store_id, reference, datetime.now(UTC)
    ):
        raise AppError(
            409,
            "not_possible_now",
            "There is no price that waits for your payment.",
            "Load the page again.",
        )
    return await _view(request, user.id)
