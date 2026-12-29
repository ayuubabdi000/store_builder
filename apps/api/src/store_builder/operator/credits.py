"""What AI work costs the operator, and what it brings in (008, FR-713). Nobody else sees it."""

from datetime import UTC, date, datetime
from typing import Annotated, Self
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request
from pydantic import Field, StringConstraints, model_validator

from store_builder.agents.schemas import Strict
from store_builder.core.database import AccessData, CostData, CreditData, PlanData, Record
from store_builder.core.days import add_months
from store_builder.core.errors import AppError, not_found
from store_builder.credits.costs import CREDIT, MILLION, is_dear, percent_of
from store_builder.credits.offer import Pack
from store_builder.credits.prices import FIRST
from store_builder.credits.purses import Ledger, NoCredits
from store_builder.credits.start import begin_of, earliest
from store_builder.usage.limits import month_of, next_month

router = APIRouter(tags=["operator"])  # inside of the operator's own, behind its gate
Charged = Annotated[int, Field(ge=0, le=1_000 * MILLION)]
LASTS = 12  # months, as those that are bought
SHOWN = ("input", "output", "search", "picture")


class ProviderCosts(Strict):
    """In millionths of a dollar: a million tokens read, or written, one search, one picture."""

    input: Charged
    output: Charged
    search: Charged
    picture: Charged


def data_of(request: Request) -> CostData:
    found: CostData = request.app.state.costs
    return found


async def _charged(request: Request) -> Record | None:
    found = await data_of(request).provider(datetime.now(UTC))
    return {name: found[name] for name in (*SHOWN, "begins")} if found else None


@router.get("/provider-costs")
async def provider_costs(request: Request) -> Record | None:
    return await _charged(request)


@router.put("/provider-costs")
async def set_provider_costs(body: ProviderCosts, request: Request) -> Record | None:
    """Counts from now. Months that are over stay as they were."""
    await data_of(request).set_provider(body.model_dump(), datetime.now(UTC))
    await request.app.state.access.note("provider_costs_changed")
    return await _charged(request)


class Prices(Strict):
    credits: dict[str, Annotated[int, Field(ge=0, le=1_000)]]

    @model_validator(mode="after")
    def all_kinds(self) -> Self:
        if set(self.credits) != set(FIRST):
            raise ValueError("Every kind of AI work needs its price, and nothing else has one.")
        return self


@router.get("/prices")
async def prices(request: Request) -> Record:
    """What work costs owners now, and what was announced."""
    credits: CreditData = request.app.state.credits
    now = datetime.now(UTC)
    return {"now": await credits.price_list(now), "next": await credits.told_prices(now)}


@router.put("/prices")
async def set_prices(body: Prices, request: Request) -> Record:
    """Cheaper ones count at once, and dearer ones after 7 days."""
    credits: CreditData = request.app.state.credits
    await credits.set_prices(body.credits, datetime.now(UTC))
    await request.app.state.access.note("prices_changed")
    return await prices(request)


class Gift(Strict):
    amount: Annotated[int, Field(ge=-100_000, le=100_000)]  # less than 0 takes them away
    why: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    turn: Annotated[int, Field(ge=0)]  # the newest change that the operator has seen

    @model_validator(mode="after")
    def something(self) -> Self:
        if self.amount == 0:
            raise ValueError("Say how many credits.")
        return self


class _Changed(Exception):
    """Something was written down since the operator looked, such as the same gift."""


@router.post("/accounts/{account_id}/credits", status_code=204)
async def give(account_id: UUID, body: Gift, request: Request) -> None:
    """An apology, or taking back what was a mistake. The owner reads the reason too."""
    if account_id == request.state.operator_id:
        raise AppError(409, "yourself", "This is your own account.", "Nothing is limited for you.")
    access: AccessData = request.app.state.access
    if await access.user({"_id": account_id}) is None:
        raise not_found()
    credits: CreditData = request.app.state.credits
    now, key = datetime.now(UTC), f"operator:{uuid4()}"

    def act(book: Ledger) -> None:
        if book.turn != body.turn:
            raise _Changed
        if body.amount > 0:
            book.add("given", body.amount, add_months(now, LASTS), key, why=body.why)
        else:
            book.remove(-body.amount, key, why=body.why)

    try:
        await credits.change(account_id, now, key, act)
    except NoCredits as few:
        raise AppError(
            409, "not_so_many", f"Only {few.left} are left.", "Take away at most so many."
        ) from None
    except _Changed:
        raise AppError(
            409,
            "credits_changed",
            "These credits have changed since you opened the page.",
            "Look at them again. Perhaps it was done already.",
        ) from None
    what = "credits_given" if body.amount > 0 else "credits_removed"
    await access.note(what, account_id, reason=f"{abs(body.amount)}. {body.why}"[:500])


async def account_credits(request: Request, account_id: UUID) -> Record:
    """For the page of one account: what is left, and the newest changes."""
    credits: CreditData = request.app.state.credits
    now = datetime.now(UTC)
    book = await credits.read(account_id, now)
    shown = ("turn", "at", "what", "amount", "after", "work", "why")
    return {
        "left": book.left,
        "runs": await credits.runs(account_id, now),
        "turn": book.turn,
        "changes": [
            {name: one.get(name) for name in shown}
            for one in await credits.listed(account_id, None, 10)
        ],
    }


async def dear_kinds(request: Request) -> list[Record]:
    """Work of this month whose cost is more than 30 percent of what its credits bring in."""
    credits: CreditData = request.app.state.credits
    now = datetime.now(UTC)
    kinds = _kinds(await data_of(request).month(month_of(now)), await credits.price_list(now))
    found = [{"kind": one["kind"], "percent": one["percent"]} for one in kinds if one["dear"]]
    return sorted(found, key=lambda one: -one["percent"])


class Selling(Strict):
    pack: Pack | None  # None: no extra credits are sold


@router.get("/credits")
async def selling(request: Request) -> Record:
    credits: CreditData = request.app.state.credits
    now = datetime.now(UTC)
    boss = request.app.state.settings.operator_account.strip().lower()
    return {
        "pack": await credits.pack(),
        "begins": await credits.begins(),
        "earliest": earliest(now),
        "without_plan": await credits.without_plan(now, boss),
        "example": await credits.example(),
        "stores": await credits.online_stores(request.state.operator_id),
    }


class ExampleStore(Strict):
    store: UUID | None


@router.put("/credits/example")
async def choose_example(body: ExampleStore, request: Request) -> Record:
    """It then takes no orders. Its business idea is shown to everybody, beside the prices."""
    credits: CreditData = request.app.state.credits
    mine = [one["id"] for one in await credits.online_stores(request.state.operator_id)]
    if body.store and body.store not in mine:
        raise AppError(
            409, "not_online", "This is no store of yours that is online.", "Publish it first."
        )
    await credits.set_example(body.store)
    chosen = "example_store_chosen" if body.store else "example_store_stopped"
    await request.app.state.access.note(chosen)
    return await selling(request)


class Day(Strict):
    day: date


def _begun() -> AppError:
    return AppError(
        409,
        "begun",
        "Credits have begun already.",
        "There is no way back, because people have paid for them.",
    )


@router.put("/credits/day")
async def choose_day(body: Day, request: Request) -> Record:
    """From the beginning of this day on, AI work costs credits, and needs a plan."""
    credits: CreditData = request.app.state.credits
    now = datetime.now(UTC)
    begins = await credits.begins()
    if begins is not None and begins <= now:
        raise _begun()
    if body.day < earliest(now):
        raise AppError(
            409,
            "too_soon",
            "Owners need at least 30 days to read about it.",
            f"The earliest day is {earliest(now):%Y-%m-%d}.",
        )
    plans: PlanData = request.app.state.plans
    if not any(one["state"] == "offered" and one.get("credits") for one in await plans.plans()):
        raise AppError(
            409,
            "nothing_to_buy",
            "No plan with credits is offered.",
            "Write the credits into one of your plans first. Otherwise nobody could go on.",
        )
    if not await credits.choose_day(begin_of(body.day), now):
        raise _begun()
    await request.app.state.access.note("credits_day_chosen", reason=f"{body.day:%Y-%m-%d}")
    return await selling(request)


@router.delete("/credits/day", status_code=204)
async def stop_day(request: Request) -> None:
    """Nothing begins, and owners read nothing about it any more."""
    if not await request.app.state.credits.choose_day(None, datetime.now(UTC)):
        raise _begun()
    await request.app.state.access.note("credits_day_stopped")


@router.put("/credits")
async def set_selling(body: Selling, request: Request) -> Record:
    """Counts for the next purchase. A page for paying that is open keeps what was agreed."""
    credits: CreditData = request.app.state.credits
    await credits.set_pack(body.pack.model_dump() if body.pack else None)
    await request.app.state.access.note("credit_pack_changed")
    return await selling(request)


@router.get("/earnings")
async def earnings(
    request: Request,
    month: Annotated[str | None, Query(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")] = None,
) -> Record:
    """One month: each kind of work, and everything together."""
    month = month or month_of(datetime.now(UTC))
    begins = datetime(int(month[:4]), int(month[5:]), 1, tzinfo=UTC)
    data = data_of(request)
    parts = await data.month(month)
    money = await data.money(begins, next_month(begins))
    credits: CreditData = request.app.state.credits
    now = datetime.now(UTC)
    kinds = _kinds(parts, await credits.price_list(now))
    cost = sum(one["cost"] for one in kinds)
    return {
        "month": month,
        "on": await credits.prices(now) is not None,
        "provider": await _charged(request),
        "kinds": sorted(kinds, key=lambda one: (-one["cost"], one["kind"])),
        "agents": _agents(await data.agents(month)),
        "cost": cost,
        "brings": sum(one["brings"] for one in kinds),
        "without_cost": sum(one["without_cost"] for one in kinds),
        "money": [{"currency": name, "minor": money[name]} for name in sorted(money)],
        # Before the server and taxes. In another currency, the operator has to calculate.
        "left": money.get("USD", 0) * MILLION // 100 - cost,
    }


def _agents(parts: list[Record]) -> list[Record]:
    """The one that uses the most text first."""
    agents = [
        {
            "agent": one["_id"],
            "answers": one["answers"],
            "again": one["again"],
            "text": one["input"] + one["output"],
            "seconds": round(one["tenths"] / one["answers"] / 10, 1),  # for one answer
        }
        for one in parts
    ]
    return sorted(agents, key=lambda one: (-one["text"], one["agent"]))


def _kinds(parts: list[Record], prices: dict[str, int]) -> list[Record]:
    names = sorted({one["_id"]["kind"] for one in parts})
    kinds = [
        _kind(name, [one for one in parts if one["_id"]["kind"] == name], prices) for name in names
    ]
    return [one for one in kinds if one["price"] or one["cost"] or one["text"]]


def _kind(name: str, parts: list[Record], prices: dict[str, int]) -> Record:
    def add(field: str, only: str | None = None) -> int:
        return sum(one[field] for one in parts if only in (None, one["_id"]["ended"]))

    count = add("count")
    known = count - add("without_cost")
    dearest = [one["highest"] for one in parts if one["highest"] is not None]
    cost, text = add("cost"), add("input") + add("output")
    # Succeeded, and brought in nothing: that is the operator's own work, and no wrong price.
    own = [one for one in parts if one["_id"]["ended"] == "succeeded" and not one["_id"]["paid"]]
    counts, brings = cost - sum(one["cost"] for one in own), add("credits") * CREDIT
    return {
        "kind": name,
        "percent": percent_of(counts, brings),
        "dear": is_dear(counts, brings),
        "price": prices.get(name, 0),
        "count": count,
        "failed": add("count", "failed"),
        "cost": cost,
        "failed_cost": add("cost", "failed"),
        "average": (cost + known // 2) // known if known else None,
        "highest": max(dearest, default=None),
        "without_cost": count - known,
        "text": text,
        "average_text": (text + count // 2) // count,
        "most_text": max(one["most_text"] for one in parts),
        "searches": add("searches"),
        "pictures": add("pictures"),
        "credits": add("credits"),
        "brings": brings,
    }
