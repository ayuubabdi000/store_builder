"""How shoppers pay an owner, and how they get their products (FR-401 to FR-405, FR-445).

The money goes from the shopper to the owner. Store Builder never receives it, and there is no field
for a card, a PIN, or a code of a payment service.
"""

from datetime import datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID, uuid4

from pydantic import BeforeValidator, Field, model_validator

from store_builder.agents.schemas import Strict
from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError
from store_builder.workspaces.text import clean_line, clean_text

MOST_METHODS = 10
MOST_AREAS = 20
SHORTEST_RETURNS = 10  # letters
Missing = Literal["email", "phone", "method", "delivery", "returns"]
# What an owner reads, in the order of the pages.
ASKS: dict[Missing, str] = {
    "email": "confirm your email address",
    "phone": "add a phone number to your contact",
    "method": "say how shoppers pay you",
    "delivery": "say where you deliver, or where products are collected",
    "returns": "write a few words about returns",
}


def _line(value: Any) -> Any:
    return clean_line(value) if isinstance(value, str) else value


def clean_returns(value: Any) -> Any:
    return clean_text(value) if isinstance(value, str) else value


Line = Annotated[str, BeforeValidator(_line)]
Money = Annotated[int, Field(ge=0, le=100_000_000)]


class Method(Strict):
    id: UUID | None = None
    kind: Literal["mobile", "bank", "cash"]
    service: Annotated[Line, Field(max_length=60)] = ""  # as people call it, such as "EVC Plus"
    number: Annotated[Line, Field(max_length=40, pattern=r"^[A-Za-z0-9 +()./-]*$")] = ""
    name: Annotated[Line, Field(max_length=80)] = ""  # who receives the money
    highest_minor: Money | None = None  # the most that somebody wants to carry in cash
    on: bool

    @model_validator(mode="after")
    def fits_its_kind(self) -> Self:
        details = (self.service, self.number, self.name)
        if self.kind == "cash" and any(details):
            raise ValueError("Cash has no number or name.")
        if self.kind != "cash" and (
            not self.service or len(self.number) < 4 or len(self.name) < 2 or self.highest_minor
        ):
            raise ValueError("Write the service, the number, and the name.")
        return self


class Area(Strict):
    id: UUID | None = None
    name: Annotated[Line, Field(min_length=1, max_length=60)]
    price_minor: Money
    time: Annotated[Line, Field(max_length=60)] = ""  # such as "1 to 2 days"


class Collect(Strict):
    on: bool = False
    place: Annotated[Line, Field(max_length=200)] = ""
    time: Annotated[Line, Field(max_length=60)] = ""

    @model_validator(mode="after")
    def has_a_place(self) -> Self:
        if self.on and not self.place:
            raise ValueError("Write where products are collected.")
        return self


class Tax(Strict):
    """The owner's own words. Store Builder suggests no rate."""

    rate: int = Field(0, ge=0, le=5_000, strict=True)  # hundredths of a percent, inside each price
    number: Annotated[Line, Field(max_length=40)] = ""
    address: Annotated[str, BeforeValidator(clean_returns), Field(max_length=300)] = ""


class Real(Strict):
    """Whether the store may take real orders."""

    state: Literal["asked", "given", "refused", "stopped"]
    reason: str | None = None
    asked_at: datetime | None = None
    decided_at: datetime | None = None


NO_TAX: Record = {"rate": 0, "number": "", "address": ""}
# What a store has before its owner has written anything.
EMPTY: Record = {
    "methods": [],
    "areas": [],
    "collect": Collect().model_dump(),
    "returns": "",
    "return_days": 14,
    "pay_hours": 48,
    "tax": NO_TAX,
    "revision": 0,
}


def is_real(about: Record) -> bool:
    """`about` is the store's own record."""
    return (about.get("real") or {}).get("state") == "given"


async def takes(store: StoreData) -> Literal["tests", "real", "nothing", "example"]:
    """Which orders a store takes now.

    The version that shoppers see must say the same as the operator's yes. One that says "you pay
    the owner" takes no tests, and one that says "this is a test" never takes a real order.
    """
    if await store.is_example():
        return "example"  # whichever version is online
    live = await store.find_one("deployments", {"status": "live"})
    version = await store.find_one("store_versions", {"_id": live["version_id"]}) if live else None
    config = (
        await store.find_one("store_configs", {"_id": version["config_id"]}) if version else None
    )
    if not config or not config["settings"].get("real"):
        return "tests"
    return "real" if is_real(await store.about()) else "nothing"


async def ways(store: StoreData) -> Record:
    # What was saved before there was a tax has none.
    return {**EMPTY, **(await store.find_one("selling", {}) or {})}


def with_ids(new: list[Any], old: list[Record]) -> list[Record]:
    """What was there keeps its ID. Everything else gets a new one, whatever was sent."""
    known = {one["id"] for one in old}
    records = []
    for one in new:
        kept = one.id if one.id in known else uuid4()
        known.discard(kept)
        # The database wants a field, or nothing at all.
        fields = one.model_dump(exclude_none=True)
        if getattr(one, "kind", None) == "cash":
            fields = {key: fields[key] for key in ("kind", "highest_minor", "on") if key in fields}
        records.append({**fields, "id": kept})
    return records


def missing_parts(selling: Record, about: Record, confirmed: bool) -> list[Missing]:
    """What an owner still has to do before a store can take real orders."""
    there: dict[Missing, bool] = {
        "email": confirmed,
        "phone": bool((about.get("contact") or {}).get("phone")),
        "method": any(one["on"] for one in selling["methods"]),
        "delivery": bool(selling["areas"]) or selling["collect"]["on"],
        "returns": len(selling["returns"]) >= SHORTEST_RETURNS,
    }
    return [name for name, done in there.items() if not done]


def incomplete(missing: list[Missing]) -> AppError:
    *first, last = [ASKS[one] for one in missing]
    todo = f"{', '.join(first)}, and {last}" if first else last
    return AppError(
        409,
        "selling_incomplete",
        "Your store is not ready for real orders yet.",
        f"First {todo}.",
        work_saved=True,
    )


def lowest_delivery(selling: Record) -> int | None:
    """The lowest price for getting the products. Collecting is free. None if there is no way."""
    prices = [area["price_minor"] for area in selling["areas"]]
    return min([*prices, *([0] if selling["collect"]["on"] else [])], default=None)
