"""What an owner sees about buying more credits (008, FR-709)."""

from datetime import datetime
from uuid import UUID

from fastapi import Request
from pydantic import Field

from store_builder.accounts.plans import CheckoutView, Coin, newest_checkout, reason_of
from store_builder.accounts.plans import Payment as PaymentView
from store_builder.agents.schemas import Strict
from store_builder.core.database import CheckoutData, PurchaseData, Record


class Pack(Strict):
    """The credits that are sold at once. The operator chooses how many, and what they cost."""

    credits: int = Field(ge=1, le=100_000)
    price_minor: int = Field(ge=1, le=100_000_000)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class Buying(Strict):
    offer: Pack | None  # nothing before credits begin, and nothing without a running plan
    how_to_pay: str | None
    reason: str
    coins: list[Coin]
    payments: list[PaymentView]  # the newest first
    checkout: CheckoutView | None


def name_of(credits: int) -> str:
    return f"{credits} credits"


async def buying(request: Request, account_id: UUID, now: datetime, *, open_: bool) -> Buying:
    """`open_` says whether this owner may buy now."""
    state = request.app.state
    data: PurchaseData = state.purchases
    checkouts: CheckoutData = state.credit_checkouts
    pack: Record | None = await state.credits.pack() if open_ else None
    coins = state.settings.coins if state.settings.payment_provider != "off" else []
    if pack and pack["currency"] != "USD":
        coins = []
    how = await data.how_to_pay()
    fields = ("credits", "price_minor", "currency", "reference", "state", "at", "why")
    return Buying(
        offer=Pack(**pack) if pack and (how or coins) else None,
        how_to_pay=how,
        reason=reason_of(account_id),
        coins=[Coin(chain=chain, token=token) for chain, token in coins],
        payments=[
            PaymentView(
                name=name_of(one["credits"]), **{name: one[name] for name in fields if name in one}
            )
            for one in await data.payments(account_id)
        ],
        checkout=newest_checkout(
            [{**one, "name": name_of(one["credits"])} for one in await checkouts.of(account_id)],
            now,
        ),
    )
