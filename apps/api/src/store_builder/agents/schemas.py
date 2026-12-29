"""What each agent hands over, and the envelope around it (agents.md, Handoff Contracts).

Agents return these. Code checks them again against the store's real records before use.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from store_builder.workspaces.text import clean_line, clean_text

TEST_NOTICE = "This is a test store. Orders are not real."  # on every page of every store
# The same in each language that a store can have.
TEST_NOTICES = {"en": TEST_NOTICE, "so": "Kani waa dukaan tijaabo ah. Dalabyadu run maaha."}
# In its place, once the operator has allowed real orders.
REAL_NOTICES = {
    "en": "You pay the owner of this store directly.",
    "so": "Lacagta waxaad si toos ah u siinaysaa milkiilaha dukaankan.",
}


def notice_of(language: str, real: bool) -> str:
    """What every page of a store has to show. No agent chooses it."""
    return (REAL_NOTICES if real else TEST_NOTICES)[language]


Agent = Literal["supervisor", "business", "brand", "product", "store_builder", "design", "code"]
Artifact = Literal["business_spec", "brand", "catalog", "store_config", "design", "code"]


Line = Annotated[str, BeforeValidator(lambda v: clean_line(v) if isinstance(v, str) else v)]
Text = Annotated[str, BeforeValidator(lambda v: clean_text(v) if isinstance(v, str) else v)]
Name = Annotated[Line, Field(min_length=1, max_length=60)]
Phrase = Annotated[Line, Field(min_length=1, max_length=200)]
Paragraph = Annotated[Text, Field(min_length=1, max_length=300)]
# Longer texts are cut, because a good answer should not be refused for its last words.
Reason = Annotated[
    str,
    BeforeValidator(lambda v: clean_text(v)[:500].rstrip() if isinstance(v, str) else v),
    Field(min_length=1, max_length=500),
]
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Minor = Annotated[int, Field(gt=0, le=100_000_000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Business


class Identity(Strict):
    customers: Paragraph
    market: Phrase
    language: Name
    positioning: Paragraph
    style: Annotated[Text, Field(max_length=300)] = ""
    given_name: Annotated[Line, Field(max_length=80)] = ""  # that the owner wrote in the brief
    name: Annotated[Line, Field(max_length=80)] = ""  # suggested, unless there is a given one


class Category(Strict):
    name: Name
    count: int = Field(ge=1, le=12)
    price_low_minor: Minor
    price_high_minor: Minor
    features: list[Phrase] = Field(default_factory=list, max_length=6)
    search_terms: list[Name] = Field(min_length=1, max_length=6)


class ProductPlan(Strict):
    currency: str
    quantity_limit: int | None = Field(None, ge=1, le=100_000)
    categories: list[Category] = Field(min_length=1, max_length=6)


class CommerceNeeds(Strict):
    currency: str
    delivery_area: Phrase
    notices: list[Phrase]
    unsupported: list[Phrase]


class Answer(Strict):
    question: Phrase
    answer: Annotated[Text, Field(max_length=300)]


class BusinessSpec(Strict):
    identity: Identity
    plan: ProductPlan
    commerce: CommerceNeeds
    assumptions: list[Phrase]
    questions: list[Answer]


# Brand


class Voice(Strict):
    tone: Phrase
    use: list[Phrase] = Field(max_length=8)
    avoid: list[Phrase] = Field(max_length=8)


class Colors(Strict):
    background: Color
    surface: Color
    text: Color
    primary: Color
    accent: Color


class Look(Strict):
    colors: Colors
    font: Name
    style_words: list[Name] = Field(max_length=6)


class BrandText(Strict):
    name: Annotated[Line, Field(min_length=1, max_length=80)]
    tagline: Annotated[Line, Field(min_length=1, max_length=160)]
    description: Annotated[Text, Field(min_length=1, max_length=1000)]
    voice: Voice


class BrandProfile(BrandText):
    look: Look
    reason: Paragraph


# Product


class NameValue(Strict):
    name: Name
    value: Phrase


class ProductOption(Strict):
    name: Name
    values: list[Name] = Field(min_length=1, max_length=50)


class CatalogProduct(Strict):
    source_id: str | None  # the marketplace find it came from. None for a sample.
    name: Annotated[Line, Field(min_length=1, max_length=120)]
    description: Annotated[Text, Field(min_length=1, max_length=2000)]
    category: Name
    attributes: list[NameValue] = Field(default_factory=list, max_length=20)
    options: list[ProductOption] = Field(default_factory=list, max_length=3)
    variants: list[dict[str, str]] = Field(default_factory=list, max_length=50)
    photo: str | None = None
    suggested_price_minor: Minor


class Catalog(Strict):
    products: list[CatalogProduct] = Field(max_length=12)
    gaps: list[Phrase] = Field(default_factory=list)


class SourceRecord(Strict):
    """Private. Never shown to shoppers."""

    marketplace: Literal["alibaba", "1688"]
    provider: str
    listing_id: str
    url: str | None
    supplier_name: str | None
    cost_minor: Minor
    cost_currency: str
    min_quantity: int | None
    exchange_rate: str | None
    found_at: str


# Design and Code. The Store Builder agent's StoreConfig is in commerce/store_config.py.


class SectionDesign(Strict):
    model_config = ConfigDict(extra="ignore")  # an extra remark harms nothing

    name: Name  # "hero", "header", "product page", and so on
    phone: Reason
    computer: Reason


class DesignSpec(Strict):
    style: dict[Name, Reason] = Field(default_factory=dict, max_length=10)
    sections: list[SectionDesign] = Field(default_factory=list, max_length=12)
    files: list[str] = Field(min_length=1, max_length=12)
    checks: list[Reason] = Field(min_length=1, max_length=10)


class CodeChange(Strict):
    files: dict[str, str]
    summary: Reason
    unmet_checks: list[Reason] = Field(default_factory=list, max_length=10)


# Supervisor


class Plan(Strict):
    request: Literal["create_store", "revise", "edit_storefront"]
    artifacts: list[Artifact]
    reason: Phrase


class RevisionRequest(Strict):
    target: Agent
    artifact: Artifact
    revision: int
    raised_by: Agent | Literal["owner", "worker"]
    code: Name
    problem: Annotated[Text, Field(min_length=1, max_length=500)]
    needed: Annotated[Text, Field(min_length=1, max_length=500)]
    field: str | None = None


class ReviewReport(Strict):
    checks: dict[str, bool]
    problems: list[RevisionRequest]
    recommendation: Phrase


class Handoff(Strict):
    """The envelope around every result. It never names the store: the worker fixes that."""

    handoff_id: str
    job_id: str
    artifact: Artifact
    revision: int
    sender: Agent = Field(serialization_alias="from")
    to: list[Agent]
    status: Literal["complete", "needs_information", "failed"]
    read: dict[str, int]
    assumptions: list[str]
    content_ref: str | None
