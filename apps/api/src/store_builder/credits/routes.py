"""What owners read about their credits, and the price of each work (008, FR-701, FR-705)."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from store_builder.accounts.plans import CheckoutView, Coin
from store_builder.accounts.plans import Payment as PaymentView
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.auth.service import User
from store_builder.core.database import CreditData, Record
from store_builder.credits.offer import Buying, Pack, buying
from store_builder.credits.prices import FREE
from store_builder.workspaces.access import Workspace, allowance, payer

router = APIRouter(tags=["credits"])
PAGE = 100


class Purse(Strict):
    kind: Literal["month", "bought", "given"]
    left: int
    until: datetime


class NextMonth(Strict):
    amount: int
    begins: datetime


class ChangeView(Strict):
    turn: int
    at: datetime
    what: Literal["month", "bought", "given", "removed", "held", "back", "ended"]
    amount: int
    after: int
    work: str | None = None
    store: str | None = None  # None also if it is gone
    by: Literal["you", "helper"] | None = None
    # Of a "held" one: whether the work goes on, was charged, or gave everything back.
    state: Literal["held", "charged", "back"] | None = None
    why: str | None = None


class NextPrices(Strict):
    begins: datetime
    credits: dict[str, int]  # only what becomes dearer


class CreditsView(Strict):
    on: bool  # whether AI work costs credits now
    runs: bool  # without a running plan, all of them wait
    left: int
    month: Purse | None  # the monthly ones together, with the first end
    others: list[Purse]
    next: NextMonth | None
    changes: list[ChangeView]  # the newest first
    more: bool
    prices: dict[str, int]  # of each kind of work now. Nothing before credits begin.
    next_prices: NextPrices | None
    offer: Pack | None
    how_to_pay: str | None
    reason: str
    coins: list[Coin]
    payments: list[PaymentView]
    checkout: CheckoutView | None


class PricesView(Strict):
    on: bool
    prices: dict[str, int]
    left: int | None  # only for the owner
    runs: bool  # without a paid plan, no AI work and no publishing begins


def data_of(request: Request) -> CreditData:
    found: CreditData = request.app.state.credits
    return found


@router.get("/account/credits")
async def mine(
    user: CurrentUser,
    request: Request,
    before: Annotated[int | None, Query(ge=1, le=2**31)] = None,
) -> CreditsView:
    return await view(request, user, before)


async def view(request: Request, user: User, before: int | None = None) -> CreditsView:
    data, now = data_of(request), datetime.now(UTC)
    book = await data.read(user.id, now)
    found = await data.listed(user.id, before, PAGE + 1)
    months = [one for one in book.purses if one["kind"] == "month"]
    month = None
    if months:
        together = sum(one["left"] for one in months)
        month = Purse(kind="month", left=together, until=min(one["until"] for one in months))
    others = [one for one in book.purses if one["kind"] != "month" and one["left"]]
    coming = await data.next_month(user.id)
    share = await allowance(request, user)
    on, runs = share is not None and share.prices is not None, await data.runs(user.id, now)
    more = await buying(request, user.id, now, open_=on and runs)
    return CreditsView(
        **{name: getattr(more, name) for name in Buying.model_fields},
        on=on,
        runs=runs,
        prices=(share.prices or {}) if share else {},
        next_prices=await next_prices(data, now) if on else None,
        left=book.left,
        month=month,
        others=[
            Purse(kind=one["kind"], left=one["left"], until=one["until"])
            for one in sorted(others, key=lambda one: one["until"])
        ],
        next=NextMonth(amount=coming["amount"], begins=coming["begins"]) if coming else None,
        changes=[_change(one, user.id) for one in found[:PAGE]],
        more=len(found) > PAGE,
    )


async def next_prices(data: CreditData, now: datetime) -> NextPrices | None:
    told, present = await data.told_prices(now), await data.price_list(now)
    dearer = {k: v for k, v in told["credits"].items() if v > present.get(k, 0)} if told else {}
    return NextPrices(begins=told["begins"], credits=dearer) if told and dearer else None


def _change(one: Record, account_id: object) -> ChangeView:
    same = ("turn", "at", "what", "amount", "after", "work", "store", "state", "why")
    by = one.get("by")
    return ChangeView(
        **{name: one[name] for name in same if name in one},
        by=None if by is None else "you" if by == account_id else "helper",
    )


@router.get("/workspaces/{workspace_id}/prices")
async def prices(workspace: Workspace, user: CurrentUser, request: Request) -> PricesView:
    """For the buttons. Helpers get no number of the owner's credits."""
    share = await allowance(request, await payer(workspace, request, user))
    if share is None or share.prices is None:
        return PricesView(on=False, prices={}, left=None, runs=True)
    left = None
    if workspace.helper is None:
        left = (await data_of(request).read(user.id, datetime.now(UTC))).left
    every = {**dict.fromkeys(FREE, 0), **share.prices}
    return PricesView(on=True, prices=every, left=left, runs=share.runs)
