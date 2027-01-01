"""Paying for a plan through a payment service: the owner's side (007, FR-601 to FR-603)."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.accounts.plans import PlanView, data_of, need_room, view
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import limit_attempts
from store_builder.core.config import Settings
from store_builder.core.database import CheckoutData, DuplicateRecord, Record, SignData
from store_builder.core.errors import AppError, not_found
from store_builder.payments.base import Coin, PaymentsAway, PaymentService, PaymentsRefused
from store_builder.payments.service import begin
from store_builder.payments.watching import SIGN
from store_builder.usage.limits import is_operator

router = APIRouter(prefix="/account/plan/checkouts", tags=["plan"])


class NewCheckout(Strict):
    plan_id: UUID
    price_minor: int = Field(ge=1)  # that the owner has seen
    chain: str = Field(min_length=1, max_length=20)
    token: str = Field(min_length=1, max_length=20)


def service_of(request: Request) -> PaymentService:
    service: PaymentService | None = request.app.state.payments
    if service is None:
        raise not_found()
    return service


def _away() -> AppError:
    return AppError(
        503,
        "payments_away",
        "The payment page cannot be opened now.",
        "Nothing was paid. Try again in some minutes, or pay in the other way.",
        work_saved=True,
    )


async def open_page(
    request: Request,
    checkouts: CheckoutData,
    account_id: UUID,
    agreed: Record,
    about: Record,
    coin: Coin,
) -> None:
    """The same for a plan and for credits."""
    settings: Settings = request.app.state.settings
    if about["currency"] != "USD" or coin not in settings.coins:
        raise AppError(
            422, "invalid_input", "Some details need fixing.", "Choose one of the coins shown.",
            fields={"token": "Choose one of the coins shown."},
        )  # fmt: skip
    if any(one["state"] in ("seen", "short") for one in await checkouts.of(account_id)):
        raise AppError(
            409,
            "payment_seen",
            "Your last payment is not finished yet.",
            "Wait until it is. You see here how far it is.",
            work_saved=True,
        )
    signs = SignData(request.app.state.mongo[settings.mongodb_database])
    try:
        await begin(checkouts, service_of(request), settings, account_id, agreed, about, coin)
    except PaymentsRefused:
        await signs.leave(SIGN, datetime.now(UTC), [SIGN])  # the operator has to do something
        raise _away() from None
    except (PaymentsAway, DuplicateRecord):
        raise _away() from None


@router.post("", status_code=201)
async def start(
    body: NewCheckout, user: CurrentUser, accounts: Accounts, request: Request
) -> PlanView:
    """Opens a payment page. It counts only once the service itself has proven the payment."""
    service_of(request)
    if is_operator(request.app.state.settings, user.email):
        raise AppError(409, "yourself", "You run Store Builder.", "Nothing is limited for you.")
    await limit_attempts(accounts, ("checkout", str(user.id), 10))
    plan = next((one for one in await data_of(request).plans() if one["_id"] == body.plan_id), None)
    if plan is None or plan["free"] or plan["state"] != "offered":
        raise AppError(
            409, "plan_ended", "This plan is not offered any more.", "Load the page again."
        )
    if plan["price_minor"] != body.price_minor:
        raise AppError(
            409,
            "price_changed",
            "The price has changed in the meantime.",
            "Load the page again, and look at it before you pay.",
        )
    await need_room(request, user.id, plan)
    agreed = {"plan_id": plan["_id"]}
    whole = ("price_minor", "months", "limits", "credits", "reserved")
    agreed |= {name: plan[name] for name in whole if name in plan}
    about = {"name": plan["name"], "currency": plan["currency"]}
    checkouts: CheckoutData = request.app.state.checkouts
    await open_page(request, checkouts, user.id, agreed, about, (body.chain, body.token))
    return await view(request, user.id)


@router.post("/look")
async def look(user: CurrentUser, accounts: Accounts, request: Request) -> PlanView:
    """For an owner who comes back. That alone changes nothing: the worker asks the service."""
    service_of(request)
    checkouts: CheckoutData = request.app.state.checkouts
    await limit_attempts(accounts, ("checkout-look", str(user.id), 30))
    await checkouts.knock({"account_id": user.id}, datetime.now(UTC))
    return await view(request, user.id)
