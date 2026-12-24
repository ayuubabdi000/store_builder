"""The interface every marketplace search adapter follows.

It only reads. Adapters make one attempt and never retry, because every call can cost money.
Text from a listing is untrusted, so it is cleaned and shortened here.
"""

from dataclasses import dataclass
from typing import Annotated, Any, Literal, Protocol

from pydantic import BaseModel, BeforeValidator, Field

from store_builder.workspaces.text import clean_line

Marketplace = Literal["alibaba", "1688"]
MARKETPLACES: tuple[Marketplace, ...] = ("alibaba", "1688")
CURRENCY: dict[Marketplace, str] = {"alibaba": "USD", "1688": "CNY"}


def _short(length: int) -> BeforeValidator:
    return BeforeValidator(lambda v: clean_line(v)[:length] if isinstance(v, str) else v)


Title = Annotated[str, _short(300), Field(min_length=1)]
Label = Annotated[str, _short(60), Field(min_length=1)]
Value = Annotated[str, _short(200), Field(min_length=1)]
Price = Annotated[int, Field(gt=0, le=100_000_000)]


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


@dataclass(frozen=True)
class SearchPhoto:
    data: bytes
    link: str = ""  # a secret public address, for services that fetch the photo themselves


class SearchUnavailable(Exception):
    """A timeout, a busy service, or a service error. Trying again can help."""


class SearchRefused(Exception):
    """Trying again cannot help. The code is one of the job failure codes."""

    def __init__(self, code: Literal["search_access", "search_credits"]) -> None:
        super().__init__(code)
        self.code = code


class MarketplaceSearch(Protocol):
    @property
    def name(self) -> str: ...

    async def search_text(
        self, marketplace: Marketplace, words: str, max_quantity: int | None
    ) -> list[Candidate]: ...

    async def search_image(
        self, marketplace: Marketplace, photo: SearchPhoto, max_quantity: int | None
    ) -> list[Candidate] | None:
        """None means that this marketplace cannot be searched with a photo."""
        ...

    async def get_details(self, marketplace: Marketplace, listing_id: str) -> Listing | None: ...


def to_minor(amount: Any) -> int | None:
    """A price from a service as whole minor units, or None if it is not a usable price."""
    if isinstance(amount, bool) or not isinstance(amount, int | float):
        return None
    minor = round(amount * 100)
    return minor if 0 < minor <= 100_000_000 else None
