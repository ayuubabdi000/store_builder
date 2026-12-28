"""The operator's plans, and the payments that wait for a yes (006, FR-533, FR-534)."""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import Field, StringConstraints, model_validator

from store_builder.accounts.plans import data_of, paid_until, reason_of
from store_builder.agents.schemas import Strict
from store_builder.core.config import Settings
from store_builder.core.database import AccessData, DuplicateRecord, PlanData, Record
from store_builder.core.errors import AppError, not_found
from store_builder.sandbox.provider import MOST_SHOPS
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
    # Either a price, or free for some days.
    price_minor: Annotated[int, Field(ge=1, le=100_000_000)] | None = None
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] | None = None
    months: Annotated[int, Field(ge=1, le=12)] | None = None
    free_days: Annotated[int, Field(ge=1, le=365)] | None = None

    @model_validator(mode="after")
    def one_kind(self) -> Self:
        paid = [self.price_minor, self.currency, self.months]
        if self.free_days is None and None in paid:
            raise ValueError("Say what it costs, in which currency, and for how many months.")
        if self.free_days is not None and paid != [None] * 3:
            raise ValueError("A free plan has no price.")
        return self

    def record(self) -> Record:
        given: dict[str, Any] = {"name": self.name, "state": self.state}
        given["limits"] = {name: getattr(self, name) for name in NORMAL}
        given["free"] = self.free_days is not None
        kind = ("free_days",) if given["free"] else ("price_minor", "currency", "months")
        return given | {name: getattr(self, name) for name in kind}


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
    ]
    return {"plans": plans, "how_to_pay": await data.how_to_pay(), "normal": NORMAL}


def _one_free() -> AppError:
    return AppError(
        409, "one_free_plan", "There is a free plan already.", "End it first, or change it."
    )


@router.get("/plans")
async def plans(request: Request) -> Record:
    return await _all(data_of(request))


@router.post("/plans", status_code=201)
async def add_plan(body: PlanBody, request: Request) -> Record:
    now = datetime.now(UTC)
    try:
        record = {"_id": uuid4(), **body.record(), "created_at": now, "updated_at": now}
        await data_of(request).add_plan(record)
    except DuplicateRecord:
        raise _one_free() from None
    await request.app.state.access.note("plan_written", reason=body.name)
    return await _all(data_of(request))


@router.put("/plans/{plan_id}")
async def change_plan(plan_id: UUID, body: PlanBody, request: Request) -> Record:
    """Counts from the next payment. What somebody has paid for stays as it was agreed."""
    try:
        if not await data_of(request).change_plan(plan_id, body.record()):
            raise not_found()  # also for a free plan that would get a price, or the other way
    except DuplicateRecord:
        raise _one_free() from None
    await request.app.state.access.note("plan_changed", reason=body.name)
    return await _all(data_of(request))


@router.put("/how-to-pay")
async def how_to_pay(body: HowToPay, request: Request) -> Record:
    """Whom owners pay. Empty means that nobody can choose a plan."""
    await data_of(request).set_how_to_pay(body.text)
    await request.app.state.access.note("how_to_pay_changed")
    return await _all(data_of(request))


@router.get("/plan-payments")
async def payments(request: Request) -> list[Record]:
    """Those that wait, the oldest first."""
    return [
        {**one, "should_say": reason_of(one["account_id"])}
        for one in await data_of(request).waiting_payments()
    ]


@router.post("/plan-payments/{payment_id}", status_code=204)
async def decide_payment(payment_id: UUID, body: PaymentDecision, request: Request) -> None:
    data, settings = data_of(request), request.app.state.settings
    now = datetime.now(UTC)
    if body.decision == "refused":
        payment = await data.refuse(payment_id, body.why, now)
    else:
        payment = await data.confirm(
            payment_id, now, lambda plan, months: paid_until(plan, months, now)
        )
    if payment is None:
        raise AppError(
            409, "decided_already", "This was decided in the meantime.", "Look at the list again."
        )
    account_id: UUID = payment["account_id"]
    if body.decision == "confirmed":
        await data.put_back(account_id, _places(settings), payment["limits"]["online"])
    access: AccessData = request.app.state.access
    money = f"{payment['price_minor'] / 100:.2f} {payment['currency']}"
    reason = f"{payment['name']}, {money}. {body.why}".strip()
    await access.note(f"plan_payment_{body.decision}", account_id, reason=reason)
    found = await access.user({"_id": account_id})
    if found and settings.mail_provider != "off":
        await access.tell(f"plan_{body.decision}", found["email"], account_id)


def _places(settings: Settings) -> int | None:
    return MOST_SHOPS if settings.deployment_provider == "server" else None
