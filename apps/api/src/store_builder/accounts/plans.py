"""What Store Builder costs an owner, and until when it is paid (006, FR-533 to FR-535).

Store Builder never receives, holds, or sends the money, and takes nothing automatically. Owners
pay the operator in their own way, and only the operator's yes makes a plan paid. The one other way
is a payment that a payment service has proven (payments/, 007). An unpaid plan
deletes nothing, and stops nobody from finishing orders, downloading, or leaving.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.order_steps import clean_reference
from store_builder.core.config import Settings
from store_builder.core.database import CheckoutData, DuplicateRecord, PlanData, Record
from store_builder.core.days import add_months
from store_builder.core.errors import AppError
from store_builder.hosting.room import Room, Rooms
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.usage.limits import is_operator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/account/plan", tags=["plan"])
NOTES = (14, 7, 1, 0)  # days before the end
LATE_NOTES = (7, 1)  # days before the stores go offline
PAUSE = 3600.0
State = Literal["none", "runs", "late", "stopped"]


def data_of(request: Request) -> PlanData:
    found: PlanData = request.app.state.plans
    return found


def paid_until(plan: Record | None, months: int, now: datetime) -> datetime:
    """Paying early adds to the end. Whoever was offline begins today."""
    runs = plan is not None and not plan["stopped"]
    return add_months(plan["paid_until"] if plan and runs else now, months)


def note_due(plan: Record, now: datetime) -> int | None:
    """The note that is due now. A short plan does not begin with a note about its end."""
    left = plan["paid_until"] - now
    length = plan["paid_until"] - plan["since"]
    due = [n for n in NOTES if left <= timedelta(days=n) and (n == 0 or timedelta(days=n) < length)]
    return min(due) if due and min(due) not in plan["warned"] else None


def late_note_due(plan: Record, grace: timedelta, now: datetime) -> int | None:
    """After the end. A short time has fewer notes, and one is enough after a break of ours."""
    left = plan["paid_until"] + grace - now
    if plan["paid_until"] > now:
        return None
    due = [n for n in LATE_NOTES if left <= timedelta(days=n) < grace]
    return min(due) if due and min(due) not in plan.get("late", []) else None


def state_of(plan: Record | None, now: datetime) -> State:
    if plan is None:
        return "none"
    if plan["stopped"]:
        return "stopped"
    return "late" if plan["paid_until"] <= now else "runs"


def reason_of(account_id: UUID) -> str:
    """What an owner writes when paying, so that the operator knows whose it is."""
    return f"SB-{account_id.hex[:8].upper()}"


# The owner


class Offer(Strict):
    id: UUID
    name: str
    price_minor: int
    currency: str
    months: int
    limits: dict[str, int]
    credits: int | None = None  # for each month
    reserved: int = 0  # how many stores get reserved power (015)
    reserved_room: Literal["yes", "not_yet"] | None = None  # whether it is there now


class Payment(Strict):
    name: str
    price_minor: int
    currency: str
    reference: str
    state: Literal["waiting", "confirmed", "refused"]
    at: datetime
    why: str | None = None
    credits: int | None = None


class Coin(Strict):
    chain: str
    token: str


class CheckoutView(Strict):
    """The newest try to pay through the payment service."""

    id: UUID
    name: str
    price_minor: int
    chain: str
    token: str
    state: Literal["open", "seen", "short", "ended", "unclear", "refused"]
    url: str | None = None  # only while it can be paid
    expires_at: datetime
    due: str
    received: str | None = None
    why: str | None = None  # only the operator's own words
    credits: int | None = None


class Idea(Strict):
    """A business idea that waits for a plan, so that the AI can begin."""

    workspace_id: UUID
    photos: int


class Ready(Strict):
    """A finished store that was never online. Publishing it needs a plan."""

    workspace_id: UUID
    name: str
    own: bool  # its owner sold before, and has other pages


class PlanView(Strict):
    state: State
    name: str | None
    paid_until: datetime | None
    offline_at: datetime | None  # when the stores go offline if nobody pays
    offers: list[Offer]
    how_to_pay: str | None
    reason: str
    payments: list[Payment]  # the newest first
    credits_on: bool = False  # then AI work and publishing need a plan, and AI work costs credits
    credits_from: datetime | None = None  # a day that was announced, and has not come
    coins: list[Coin] = Field(default_factory=list)  # to pay with at once
    checkout: CheckoutView | None = None
    room: Literal["free", "upfront", "none"] = "free"  # for a store of theirs
    months_needed: int | None = None  # at least, if a server would have to be bought
    waits: Literal["told", "paid"] | None = None
    idea: Idea | None = None
    ready: Ready | None = None


class NewPayment(Strict):
    plan_id: UUID
    price_minor: int = Field(ge=0)  # that the owner has seen
    currency: str = Field(min_length=3, max_length=3)
    reference: str = Field(min_length=1, max_length=200)


def _only(model: type[Strict], record: Record) -> Record:
    return {name: record[name] for name in model.model_fields if name in record}


def newest_checkout(found: list[Record], now: datetime) -> CheckoutView | None:
    """The newest that somebody should know of. A paid one is a payment, and shown there."""
    shown = [one for one in found if "due" in one and one["state"] != "failed"]
    if not shown or shown[0]["state"] == "paid":
        return None
    one = shown[0]
    over = one["state"] in ("ended", "refused")
    if over and now - one["updated_at"] > timedelta(days=1):
        return None
    given = _only(CheckoutView, one) | {"id": one["_id"]}
    given["url"] = one["url"] if one["state"] == "open" and one["expires_at"] > now else None
    given["why"] = one.get("why") if one["state"] == "refused" else None
    return CheckoutView(**given)


async def room_for(request: Request, account_id: UUID) -> Room:
    state, now = request.app.state, datetime.now(UTC)
    has_plan = state_of(await data_of(request).of(account_id), now) in ("runs", "late")
    rooms = Rooms(state.places, state.hosting, state.orders, state.settings)
    return await rooms.for_owner(account_id, has_plan=has_plan, now=now)


async def power_for(request: Request, account_id: UUID, offer: Record) -> bool:
    """Whether the reserved power of this offer is really there (015, FR-1416)."""
    state, now = request.app.state, datetime.now(UTC)
    plan = await data_of(request).of(account_id)
    rooms = Rooms(state.places, state.hosting, state.orders, state.settings)
    runs = plan if state_of(plan, now) in ("runs", "late") else None
    return await rooms.for_power(account_id, runs, offer, now)


async def need_room(request: Request, account_id: UUID, plan: Record) -> None:
    """Looked at again when somebody pays, because the page may be old (FR-908)."""
    if plan.get("reserved") and not await power_for(request, account_id, plan):
        raise AppError(
            409,
            "no_reserved_power",
            "Reserved power is not available yet, so please do not pay now.",
            "Choose another plan. The person who runs Store Builder can be told that you want it.",
            work_saved=True,
        )
    if not (await room_for(request, account_id)).allows(plan):
        raise AppError(
            409,
            "no_room",
            "There is no room for another store any more, so please do not pay now.",
            "Load the page again. It says what is possible, and can tell you when there is room.",
            work_saved=True,
        )


async def _says(
    request: Request, account_id: UUID, offer: Record
) -> Literal["yes", "not_yet"] | None:
    if not offer.get("reserved"):
        return None
    return "yes" if await power_for(request, account_id, offer) else "not_yet"


async def view(request: Request, account_id: UUID) -> PlanView:
    data, settings = data_of(request), request.app.state.settings
    now = datetime.now(UTC)
    coins = settings.coins if settings.payment_provider != "off" else []
    checkouts: CheckoutData = request.app.state.checkouts
    plan = await data.of(account_id)
    how = await data.how_to_pay()
    offers = [one for one in await data.plans() if one["state"] == "offered" and not one["free"]]
    if not how:  # then only what can be paid at once
        offers = [one for one in offers if coins and one["currency"] == "USD"]
    room = await room_for(request, account_id)
    offers = [one for one in offers if room.allows(one)]
    upfront = room.room == "upfront" and bool(offers)
    end = plan["paid_until"] if plan else None
    begins: datetime | None = await request.app.state.credits.begins()
    return PlanView(
        credits_on=begins is not None and begins <= now,
        credits_from=begins if begins and begins > now else None,
        state=state_of(plan, now),
        name=plan["name"] if plan else None,
        paid_until=end,
        offline_at=end + await data.grace() if end else None,
        offers=[
            Offer(
                id=one["_id"],
                reserved_room=await _says(request, account_id, one),
                **_only(Offer, one),
            )
            for one in offers
        ],
        how_to_pay=how,
        reason=reason_of(account_id),
        payments=[Payment(**_only(Payment, one)) for one in await data.payments(account_id)],
        coins=[Coin(chain=chain, token=token) for chain, token in coins],
        checkout=newest_checkout(await checkouts.of(account_id), now),
        # Without a plan that covers it, a server that could be bought helps nobody.
        room="none" if room.room == "upfront" and not upfront else room.room,
        months_needed=min(one["months"] for one in offers) if upfront else None,
        waits=await request.app.state.places.waits(account_id),
        idea=Idea(**idea) if (idea := await data.waiting_idea(account_id)) else None,
        ready=Ready(**ready) if (ready := await data.ready_store(account_id)) else None,
    )


def reference_of(text: str) -> str:
    """The number of a payment, as the owner typed it."""
    reference = clean_reference(text)
    if reference is None:
        raise AppError(
            422,
            "invalid_input",
            "Some details need fixing.",
            "The number of a payment has 4 to 40 letters and digits.",
            fields={"reference": "That does not look like the number of a payment."},
        )
    return reference


def payment_waiting() -> AppError:
    return AppError(
        409,
        "payment_waiting",
        "Your last payment is still being checked.",
        "Wait for the answer. Your stores stay online until then.",
        work_saved=True,
    )


@router.get("")
async def read(user: CurrentUser, request: Request) -> PlanView:
    return await view(request, user.id)


@router.post("/payments", status_code=201)
async def pay(body: NewPayment, user: CurrentUser, request: Request) -> PlanView:
    """The owner says that they have paid. It counts once the operator has confirmed it."""
    data = data_of(request)
    if is_operator(request.app.state.settings, user.email):
        raise AppError(409, "yourself", "You run Store Builder.", "Nothing is limited for you.")
    plan = next((one for one in await data.plans() if one["_id"] == body.plan_id), None)
    if plan is None or plan["free"] or plan["state"] != "offered" or not await data.how_to_pay():
        raise AppError(
            409, "plan_ended", "This plan is not offered any more.", "Load the page again."
        )
    if (plan["price_minor"], plan["currency"]) != (body.price_minor, body.currency):
        raise AppError(
            409,
            "price_changed",
            "The price has changed in the meantime.",
            "Load the page again, and look at it before you pay.",
        )
    await need_room(request, user.id, plan)
    agreed = {one: plan[one] for one in ("name", "price_minor", "currency", "months", "limits")}
    agreed |= {one: plan[one] for one in ("credits", "reserved") if one in plan}
    payment = {
        "_id": uuid4(),
        "account_id": user.id,
        "plan_id": plan["_id"],
        **agreed,
        "reference": reference_of(body.reference),
        "state": "waiting",
        "at": datetime.now(UTC),
    }
    try:
        await data.add_payment(payment)
    except DuplicateRecord:
        raise payment_waiting() from None
    logger.info("plan payment sent", extra={"user_id": user.id})
    return await view(request, user.id)


@router.post("/wait")
async def wait(user: CurrentUser, request: Request) -> PlanView:
    """The owner wants to be told when there is room."""
    if (await room_for(request, user.id)).room == "free":
        raise AppError(
            409, "room_free", "There is room for your store.", "Choose a plan, or publish."
        )
    await request.app.state.places.ask_to_know(user.id, datetime.now(UTC))
    return await view(request, user.id)


@router.delete("/wait")
async def do_not_wait(user: CurrentUser, request: Request) -> PlanView:
    """Whoever has paid stays first in line."""
    await request.app.state.places.do_not_tell(user.id)
    return await view(request, user.id)


# The timer


async def bring_back(data: PlanData, settings: Settings) -> int:
    """The stores of everybody whose plan has begun, and that are not back yet. Safe to repeat."""
    places = MOST_SHOPS if settings.deployment_provider == "server" else None
    waiting = await data.to_put_back()
    for account_id, until in waiting:
        may_wait = places is not None and settings.hosting_provider != "off"
        all_back = await data.put_back(account_id, places, may_wait=may_wait)
        if may_wait and places is not None:
            await data.wait_if_full(account_id, places, datetime.now(UTC))
        if all_back:  # otherwise it is tried again, until there is a place
            await data.is_back(account_id, until)
    return len(waiting)


async def look(data: PlanData, settings: Settings, now: datetime) -> dict[str, int]:
    """Sends notes, and takes stores offline some days after the end."""
    mail = settings.mail_provider != "off"
    boss = settings.operator_account.strip().lower()
    await bring_back(data, settings)  # if the program stopped before it had done so
    told = stopped = 0
    grace = await data.grace()
    for user in await data.ending(now + timedelta(days=max(NOTES))):
        plan = user["plan"]
        if plan["stopped"] or user["email"].lower() == boss:
            continue
        if plan["paid_until"] + grace <= now:
            # Never while the operator still has to look at a payment.
            stopped += await data.stop(user["_id"], plan["paid_until"], mail)
        elif (days := late_note_due(plan, grace, now)) is not None:
            told += await data.warn_late(user["_id"], plan["paid_until"], days, mail)
        elif (days := note_due(plan, now)) is not None:
            told += await data.warn(user["_id"], plan["paid_until"], days, mail)
    return {"told": told, "stopped": stopped}


async def look_after_plans(data: PlanData, settings: Settings, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            done = await look(data, settings, datetime.now(UTC))
            if any(done.values()):
                logger.info("plans looked at", extra=done)
        except Exception:  # tried again an hour later
            logger.exception("could not look at the plans")
        await asyncio.sleep(pause)
