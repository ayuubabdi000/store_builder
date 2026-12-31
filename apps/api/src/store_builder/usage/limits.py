"""How much an owner may use, and what each kind of work needs (FR-328 to FR-330)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from store_builder.core.config import Settings
from store_builder.core.database import LimitReached, Record, UsageData
from store_builder.core.errors import AppError
from store_builder.credits.purses import NoCredits

COUNTED = ("ai", "searches", "pictures")
# Proposed in specs/004-real-users/spec.md. The operator can change them, also for one person.
NORMAL = {"stores": 3, "online": 1, "ai": 30, "searches": 100, "pictures": 60}
NEAR = 0.8  # from here on, a note says that it runs out


@dataclass(frozen=True)
class Needs:
    """What a job may use at most. It takes this when it starts, and gives the rest back."""

    ai: int = 0
    searches: int = 0
    pictures: int = 0
    photos: int = 0  # that an AI looks at. They count as one piece of AI work.
    least: int = 1  # with so few searches it still makes sense


NOTHING = Needs()
NEEDS = {
    "create_store": Needs(ai=1, searches=30, least=10),
    "create_brand": Needs(ai=1),
    "create_products": Needs(ai=1, searches=30, least=10),
    "create_samples": Needs(ai=1),
    # Both also use a little AI, but one limit for them is enough.
    "search_products": Needs(searches=30, least=2),
    "add_product": Needs(searches=2, least=1),
    "create_image": Needs(pictures=1),
    "change_image": Needs(pictures=1),
    "build_store": Needs(ai=1),
    "update_store": Needs(ai=1),
    "edit_store": Needs(ai=1),
}


@dataclass(frozen=True)
class Allowance:
    account_id: UUID
    limits: dict[str, int]
    # From the day on which credits begin (008), work costs credits, and only stores are limited.
    prices: dict[str, int] | None = None
    agreed: int | None = None  # the price that was on the button
    runs: bool = True  # whether a plan is paid now. Asked again when work really begins.

    @property
    def needs_plan(self) -> bool:
        return self.prices is not None and not self.runs


def month_of(now: datetime) -> str:
    return f"{now:%Y-%m}"


def next_month(now: datetime) -> datetime:
    year, month = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
    return datetime(year, month, 1, tzinfo=UTC)


def is_operator(settings: Settings, email: str) -> bool:
    wanted = settings.operator_account.strip().lower()
    return bool(wanted) and email.lower() == wanted


async def allowance_of(
    settings: Settings, usage: UsageData, account_id: UUID, email: str
) -> Allowance | None:
    """None means that nothing is limited."""
    if settings.owner_limits == "off" or is_operator(settings, email):
        return None
    limits = {**NORMAL, **await usage.limits_of(account_id)}
    now = datetime.now(UTC)
    return Allowance(
        account_id, limits, await usage.prices(now), runs=await usage.has_plan(account_id, now)
    )


WHAT = {
    "stores": ("You can have {limit} stores.", "Delete one that you do not need."),
    "online": (
        "You can have {limit} at a time online.",
        "Take another store offline first.",
    ),
    "ai": ("You have used your AI work for this month: {limit}.", ""),
    "searches": ("You have used your product searches for this month: {limit}.", ""),
    "pictures": ("There are not enough pictures left for this month. You have {limit}.", ""),
}


def limit_reached(reached: LimitReached) -> AppError:
    message, action = WHAT[reached.what]
    if reached.limit == 0:  # waiting for next month, or deleting something, would not help
        action = "Look at “Your account”. Everything that you made is safe."
    again = f"{next_month(datetime.now(UTC)):%B} 1"
    return AppError(
        409,
        "limit_reached",
        message.format(limit=reached.limit),
        action or f"It begins again on {again}. Everything else still works, also by hand.",
        work_saved=True,
        fields=None,
    )


async def use_of(usage: UsageData, allowance: Allowance | None) -> dict[str, Record]:
    """What an owner sees: used, limit, and when it begins again."""
    if allowance is None:
        return {}
    now = datetime.now(UTC)
    found = await usage.read(allowance.account_id, month_of(now))
    return {
        name: {
            "used": found.get(name, 0),
            "limit": limit,
            "resets_at": next_month(now) if name in COUNTED else None,
        }
        for name, limit in allowance.limits.items()
        if allowance.prices is None or name not in COUNTED
    }


# Credits (008)


def no_plan(*, helper: bool = False) -> AppError:
    return AppError(
        409,
        "no_plan",
        "This needs a plan that is paid.",
        "Ask the owner of this store."
        if helper
        else "Choose one under “Your plan”. Everything that you made is safe.",
        work_saved=True,
    )


def no_credits(found: NoCredits, *, helper: bool) -> AppError:
    """A helper learns no numbers of the owner."""
    if helper:
        message, action = "There are not enough credits for this.", "Ask the owner of this store."
    else:
        message = f"This costs {found.price} credits, and you have {found.left}."
        action = (
            f"{found.price - found.left} more are needed. “Your credits” in your account says when "
            "new ones come, and how to get more."
        )
    return AppError(409, "no_credits", message, action, work_saved=True)


def price_changed() -> AppError:
    return AppError(
        409,
        "price_changed",
        "This costs something else now. Nothing was started.",
        "Look at the price on the button, and press again if you agree.",
        work_saved=True,
    )
