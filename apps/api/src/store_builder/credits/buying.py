"""Buying more credits, in the same two ways as a plan (008, FR-709, FR-710).

Store Builder never touches the money. Credits arrive only when the operator, or the payment service
itself, has said that it is there.
"""

import logging
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.accounts.plans import payment_waiting, reference_of
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import limit_attempts
from store_builder.core.database import CreditData, DuplicateRecord, PurchaseData, Record
from store_builder.core.errors import AppError
from store_builder.credits.routes import CreditsView, view
from store_builder.payments.routes import open_page, service_of
from store_builder.usage.limits import is_operator, no_plan

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/account/credits", tags=["credits"])


class ByHand(Strict):
    credits: int = Field(ge=1)  # both numbers as the owner has seen them
    price_minor: int = Field(ge=1)
    currency: str = Field(min_length=3, max_length=3)
    reference: str = Field(min_length=1, max_length=200)


class WithCoin(Strict):
    credits: int = Field(ge=1)
    price_minor: int = Field(ge=1)
    chain: str = Field(min_length=1, max_length=20)
    token: str = Field(min_length=1, max_length=20)


async def _pack(
    request: Request, account_id: UUID, email: str, credits: int, price_minor: int, currency: str
) -> Record:
    """What is sold now, if it is exactly what the owner has seen."""
    if is_operator(request.app.state.settings, email):
        raise AppError(409, "yourself", "You run Store Builder.", "Nothing is limited for you.")
    data: CreditData = request.app.state.credits
    now = datetime.now(UTC)
    pack = await data.pack()
    if pack is None or await data.prices(now) is None:
        raise AppError(
            409, "pack_ended", "These credits are not offered now.", "Load the page again."
        )
    if not await data.runs(account_id, now):
        raise no_plan()
    seen = {"credits": credits, "price_minor": price_minor, "currency": currency}
    if pack != seen:
        raise AppError(
            409,
            "price_changed",
            "The price has changed in the meantime.",
            "Load the page again, and look at it before you pay.",
        )
    return pack


@router.post("/payments", status_code=201)
async def pay(body: ByHand, user: CurrentUser, request: Request) -> CreditsView:
    """The owner says that they have paid. The operator looks, and only then credits arrive."""
    pack = await _pack(request, user.id, user.email, body.credits, body.price_minor, body.currency)
    data: PurchaseData = request.app.state.purchases
    if not await data.how_to_pay():
        raise AppError(
            409, "pack_ended", "These credits are not offered now.", "Load the page again."
        )
    payment = {
        "_id": uuid4(),
        "account_id": user.id,
        **pack,
        "reference": reference_of(body.reference),
        "state": "waiting",
        "at": datetime.now(UTC),
    }
    try:
        await data.add_payment(payment)
    except DuplicateRecord:
        raise payment_waiting() from None
    logger.info("credit payment sent", extra={"user_id": user.id})
    return await view(request, user)


@router.post("/checkouts", status_code=201)
async def start(
    body: WithCoin, user: CurrentUser, accounts: Accounts, request: Request
) -> CreditsView:
    """Opens a payment page. Credits arrive once the service itself has proven the payment."""
    service_of(request)
    await limit_attempts(accounts, ("checkout", str(user.id), 10))
    pack = await _pack(request, user.id, user.email, body.credits, body.price_minor, "USD")
    agreed = {"credits": pack["credits"], "price_minor": pack["price_minor"]}
    checkouts = request.app.state.credit_checkouts
    await open_page(
        request, checkouts, user.id, agreed, {"currency": "USD"}, (body.chain, body.token)
    )
    return await view(request, user)


@router.post("/checkouts/look")
async def look(user: CurrentUser, accounts: Accounts, request: Request) -> CreditsView:
    """For an owner who comes back. That alone changes nothing: the worker asks the service."""
    service_of(request)
    await limit_attempts(accounts, ("checkout-look", str(user.id), 30))
    checkouts = request.app.state.credit_checkouts
    await checkouts.knock({"account_id": user.id}, datetime.now(UTC))
    return await view(request, user)
