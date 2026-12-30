"""The interface every marketplace search adapter follows.

It only reads. Adapters make one attempt and never retry, because every call can cost money.
Text from a listing is untrusted, so it is cleaned and shortened here.
"""

import re
from dataclasses import dataclass
from typing import Annotated, Any, Literal, Protocol

from pydantic import BaseModel, BeforeValidator, Field

from store_builder.workspaces.text import clean_line

# Only Alibaba is searched, as the owner decided on 2026-12-30. Products that were found on 1688
# before stay in their stores, and their prices are still looked at.
Marketplace = Literal["alibaba", "1688"]
CURRENCY: dict[Marketplace, str] = {"alibaba": "USD", "1688": "CNY"}


def _short(length: int) -> BeforeValidator:
    return BeforeValidator(lambda v: clean_line(v)[:length] if isinstance(v, str) else v)


Title = Annotated[str, _short(300), Field(min_length=1)]
Label = Annotated[str, _short(60), Field(min_length=1)]
Value = Annotated[str, _short(200), Field(min_length=1)]
Price = Annotated[int, Field(gt=0, le=100_000_000)]


Percent = Annotated[int, Field(ge=0, le=100)]


class Facts(BaseModel):
    """What the marketplace says about a supplier. Nobody has checked it. None is "not known"."""

    verified: bool | None = None
    ready_to_ship: bool | None = None
    years: Percent | None = None
    score: Annotated[int, Field(ge=0, le=500)] | None = None  # stars in hundredths
    count: Annotated[int, Field(ge=0, le=1_000_000_000)] | None = None  # how many gave them
    response: Percent | None = None  # of all questions
    on_time: Percent | None = None
    delivery: Annotated[str, _short(100), Field(min_length=1)] | None = None  # in its own words

    def or_else(self, other: "Facts") -> "Facts":
        """These, and from the other ones what is missing here. Stars stay with their number."""
        mine = self.model_dump(exclude_none=True)
        theirs = other.model_dump(exclude_none=True)
        if "score" in mine:
            theirs.pop("score", None)
            theirs.pop("count", None)
        return Facts(**{**theirs, **mine})


class Candidate(BaseModel):
    """One search result."""

    marketplace: Marketplace
    listing_id: str = Field(pattern=r"^[\w-]{1,64}$")
    title: Title
    price_minor: Price | None = None  # for the smallest order
    currency: str
    min_quantity: int | None = Field(None, ge=1)
    supplier_name: Annotated[str, _short(200)] | None = None
    url: str | None = None
    photo_url: str | None = None
    facts: Facts = Field(default_factory=Facts)
    fit: Percent = 50  # how well it fits the search, from sourcing/ranking.py
    paid_place: bool = False


class ListingAttribute(BaseModel):
    name: Label
    value: Value


class ListingOption(BaseModel):
    name: Label
    values: list[Label] = Field(min_length=1)


class ListingVariant(BaseModel):
    choices: list[Label]  # one for each option, in the same order
    price_minor: Price | None = None


class Listing(Candidate):
    """Everything known about one product."""

    attributes: list[ListingAttribute] = Field(default_factory=list)
    options: list[ListingOption] = Field(default_factory=list)
    variants: list[ListingVariant] = Field(default_factory=list)
    weight_grams: Annotated[int, Field(ge=1, le=1_000_000)] | None = None  # with its packing


@dataclass(frozen=True)
class SearchPhoto:
    data: bytes
    link: str = ""  # a secret public address, for services that fetch the photo themselves


class SearchUnavailable(Exception):
    """A timeout, a busy service, or a service error. Trying again can help."""


class ListingGone(Exception):
    """The marketplace says that this product is not there any more."""


class SearchRefused(Exception):
    """Trying again cannot help. The code is one of the job failure codes."""

    def __init__(self, code: Literal["search_access", "search_credits"]) -> None:
        super().__init__(code)
        self.code = code


class MarketplaceSearch(Protocol):
    @property
    def name(self) -> str: ...

    async def search_text(
        self,
        words: str,
        max_quantity: int | None,
        *,
        verified: bool = False,
        ready: bool = False,
    ) -> list[Candidate]:
        """The best fitting first. `verified` and `ready` leave out all others."""
        ...

    async def search_image(
        self,
        photo: SearchPhoto,
        max_quantity: int | None,
        *,
        verified: bool = False,
        ready: bool = False,
    ) -> list[Candidate]:
        """Products that look like the photo, the most similar first."""
        ...

    async def get_details(
        self, marketplace: Marketplace, listing_id: str, *, fresh: bool = False
    ) -> Listing | None:
        """Raises ListingGone only if the marketplace clearly says so. `fresh` asks the marketplace
        itself, and not what the service still knows from today."""
        ...


def percent(value: Any) -> int | None:
    """Reads 99.3 and "99.3%". Everything else is not known."""
    if isinstance(value, str):
        found = re.fullmatch(r"\s*(\d{1,3}(?:\.\d+)?)\s*%?\s*", value)
        value = float(found[1]) if found else None
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return round(value) if 0 <= value <= 100 else None


def stars(score: Any, count: Any) -> dict[str, int]:
    """Both or none, because a score alone says nothing."""
    numbers = all(isinstance(v, int | float) and not isinstance(v, bool) for v in (score, count))
    if not numbers or not 0 < score <= 5 or count < 1:
        return {}
    return {"score": round(score * 100), "count": int(count)}


def grams(kilos: Any) -> int | None:
    """A weight from a service in whole grams. Nobody guesses one that is missing."""
    if isinstance(kilos, bool) or not isinstance(kilos, int | float) or not 0 < kilos <= 1000:
        return None
    return max(1, round(kilos * 1000))


def to_minor(amount: Any) -> int | None:
    """A price from a service as whole minor units, or None if it is not a usable price."""
    if isinstance(amount, bool) or not isinstance(amount, int | float):
        return None
    minor = round(amount * 100)
    return minor if 0 < minor <= 100_000_000 else None
