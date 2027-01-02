"""The operator's plans, and the payments that wait for a yes (006, FR-533, FR-534)."""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import Field, StringConstraints, model_validator

from store_builder.accounts.activation import confirm_by_hand, confirm_checkout
from store_builder.accounts.plans import data_of, reason_of
from store_builder.agents.schemas import Strict
from store_builder.core.config import Settings
from store_builder.core.database import AccessData, CheckoutData, PaymentData, PlanData, Record
from store_builder.core.errors import AppError, not_found
from store_builder.credits.offer import name_of
from store_builder.usage.limits import NORMAL

router = APIRouter(tags=["operator"])  # inside of the operator's own, behind its gate
Whole = Annotated[int, Field(ge=0, le=100_000)]


class PlanBody(Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    state: Literal["offered", "ended"] = "offered"
    stores: Whole
    online: Whole
    ai: Whole
    searches: Whole
    pictures: Whole
    credits: Annotated[int, Field(ge=1, le=100_000)] | None = None  # for each month (008)
    reserved: Annotated[int, Field(ge=0, le=100)] = 0  # stores with reserved power (015)
    # There is no free plan (FR-707 of 008).
    price_minor: Annotated[int, Field(ge=1, le=100_000_000)]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
    months: Annotated[int, Field(ge=1, le=12)]

    @model_validator(mode="after")
    def fits(self) -> Self:
        if self.reserved > self.online:
            raise ValueError("Only a store that is online can have reserved power.")
        return self

    def record(self) -> Record:
        given: dict[str, Any] = self.model_dump(
            include={"name", "state", "price_minor", "currency", "months"}
        )
        given["limits"] = {name: getattr(self, name) for name in NORMAL}
        given["free"] = False  # the version before asks for it
        more = {"credits": self.credits, "reserved": self.reserved}
        return given | {name: count for name, count in more.items() if count}


class HowToPay(Strict):
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class PaymentDecision(Strict):
    decision: Literal["confirmed", "refused"]
    why: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""

    @model_validator(mode="after")
    def needs_a_reason(self) -> Self:
        if self.decision == "refused" and len(self.why) < 3:
            raise ValueError("Say why, because the owner reads it.")
        return self


async def _all(data: PlanData) -> Record:
    plans = [
        {"id": one["_id"], **{k: v for k, v in one.items() if k != "_id"}}
        for one in await data.plans()
        if not one["free"]
    ]
    return {"plans": plans, "how_to_pay": await data.how_to_pay(), "normal": NORMAL}


@router.get("/plans")
async def plans(request: Request) -> Record:
    return await _all(data_of(request))


@router.post("/plans", status_code=201)
async def add_plan(body: PlanBody, request: Request) -> Record:
    now = datetime.now(UTC)
    record = {"_id": uuid4(), **body.record(), "created_at": now, "updated_at": now}
    await data_of(request).add_plan(record)
    await request.app.state.access.note("plan_written", reason=body.name)
    return await _all(data_of(request))


@router.put("/plans/{plan_id}")
async def change_plan(plan_id: UUID, body: PlanBody, request: Request) -> Record:
    """Counts from the next payment. What somebody has paid for stays as it was agreed."""
    if not await data_of(request).change_plan(plan_id, body.record()):
        raise not_found()
    await request.app.state.access.note("plan_changed", reason=body.name)
    return await _all(data_of(request))


@router.put("/how-to-pay")
async def how_to_pay(body: HowToPay, request: Request) -> Record:
    """Whom owners pay. Empty means that nobody can choose a plan."""
    await data_of(request).set_how_to_pay(body.text)
    await request.app.state.access.note("how_to_pay_changed")
    return await _all(data_of(request))


def _sold(request: Request) -> tuple[PaymentData, ...]:
    """Plans and extra credits. The number of a payment belongs to only one of them."""
    return data_of(request), request.app.state.purchases


def _marked(one: Record, buys: str) -> Record:
    named = one.get("name") or name_of(one["credits"])
    return {**one, "buys": buys, "name": named, "months": one.get("months")}


@router.get("/plan-payments")
async def payments(request: Request) -> list[Record]:
    """Those that wait, the oldest first."""
    found = [
        {**_marked(one, data.BUYS), "should_say": reason_of(one["account_id"])}
        for data in _sold(request)
        for one in await data.waiting_payments()
    ]
    return sorted(found, key=lambda one: one["at"])


@router.post("/plan-payments/{payment_id}", status_code=204)
async def decide_payment(payment_id: UUID, body: PaymentDecision, request: Request) -> None:
    settings, now = request.app.state.settings, datetime.now(UTC)
    for data in _sold(request):
        if body.decision == "refused":
            payment = await data.refuse(payment_id, body.why, now)
        else:
            payment = await confirm_by_hand(data, settings, payment_id, now)
        if payment is not None:
            return await _tell(request, _marked(payment, data.BUYS), body.decision, body.why)
    raise _decided_already()


def _decided_already() -> AppError:
    return AppError(
        409, "decided_already", "This was decided in the meantime.", "Look at the list again."
    )


async def _tell(
    request: Request, payment: Record, decision: Literal["confirmed", "refused"], why: str
) -> None:
    """Into the record that nobody can change, and to the owner."""
    account_id: UUID = payment["account_id"]
    settings: Settings = request.app.state.settings
    access: AccessData = request.app.state.access
    money = f"{payment['price_minor'] / 100:.2f} {payment['currency']}"
    reason = f"{payment['name']}, {money}. {why}".strip()
    await access.note(f"{payment['buys']}_payment_{decision}", account_id, reason=reason)
    found = await access.user({"_id": account_id})
    if found and settings.mail_provider != "off":
        await access.tell(f"{payment['buys']}_{decision}", found["email"], account_id)


# Payments through the payment service (007). Only the unclear ones need a decision.

UNDECIDED = ("unclear", "short", "ended")


class CheckoutDecision(Strict):
    decision: Literal["paid", "refused"]
    why: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


def _pages(request: Request) -> tuple[tuple[CheckoutData, PaymentData], ...]:
    state = request.app.state
    return (state.checkouts, state.plans), (state.credit_checkouts, state.purchases)


@router.get("/checkouts")
async def checkouts(request: Request) -> list[Record]:
    """The unclear ones first, then the newest."""
    about = ("account_id", "email", "name", "price_minor", "currency", "chain", "token", "is_test")
    came = ("state", "due", "received", "tx", "why", "created_at", "expires_at", "payment_id")
    found = [
        _marked(one, pages.buys) for pages, _ in _pages(request) for one in await pages.listed()
    ]
    found.sort(key=lambda one: one["created_at"], reverse=True)
    found.sort(key=lambda one: one["state"] != "unclear")
    return [
        {"id": one["_id"], **{name: one.get(name) for name in ("buys", *about, *came)}}
        for one in found
    ]


@router.post("/checkouts/{checkout_id}", status_code=204)
async def decide_checkout(checkout_id: UUID, body: CheckoutDecision, request: Request) -> None:
    """For money that arrived late, or not as agreed. The operator looks into the wallet first."""
    settings, now = request.app.state.settings, datetime.now(UTC)
    for pages, data in _pages(request):
        if body.decision == "refused":
            done = await pages.refuse(checkout_id, UNDECIDED, body.why)
        else:
            given = {"why": body.why}
            done = await confirm_checkout(data, settings, checkout_id, UNDECIDED, given, now)
        if done is not None:
            decision: Literal["confirmed", "refused"] = (
                "confirmed" if body.decision == "paid" else "refused"
            )
            return await _tell(request, _marked(done, data.BUYS), decision, body.why)
    raise _decided_already()
