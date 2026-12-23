"""What each agent hands over, and the envelope around it (agents.md, Handoff Contracts).

Agents return these. Code checks them again against the store's real records before use.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from store_builder.workspaces.text import clean_line, clean_text

Agent = Literal["supervisor", "business", "brand", "product", "store_builder", "design", "code"]
Artifact = Literal["business_spec", "brand", "catalog", "store_config", "design", "code"]


Line = Annotated[str, BeforeValidator(lambda v: clean_line(v) if isinstance(v, str) else v)]
Text = Annotated[str, BeforeValidator(lambda v: clean_text(v) if isinstance(v, str) else v)]
Name = Annotated[Line, Field(min_length=1, max_length=60)]
Phrase = Annotated[Line, Field(min_length=1, max_length=200)]
Paragraph = Annotated[Text, Field(min_length=1, max_length=300)]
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
    given_name: Annotated[Line, Field(max_length=80)] = ""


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


# Store Builder agent, Design, and Code


class StoreConfig(Strict):
    navigation: list[dict[str, Any]]
    collections: list[dict[str, Any]]
    home: dict[str, Any]
    catalog: dict[str, Any]
    pages: dict[str, Any]
    footer: str
    commerce: dict[str, Any]


class DesignSpec(Strict):
    style: dict[str, Any]
    sections: list[dict[str, Any]]
    image_descriptions: list[Paragraph]
    files: list[str]
    checks: list[Phrase]


class CodeChange(Strict):
    files: dict[str, str]
    summary: Paragraph
    unmet_checks: list[Phrase] = Field(default_factory=list)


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
