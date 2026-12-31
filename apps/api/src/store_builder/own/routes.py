"""What an owner brings along: their word for photos, and their business (012).

Nothing here asks an AI. The business is kept where today's pages keep it: in the brief, the
contact, and the brand. So nobody has to say anything twice.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import AfterValidator, Field

from store_builder.agents.schemas import Color, Line, Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import User
from store_builder.commerce.brand import latest_brand, save_own, to_profile
from store_builder.commerce.selling import ways
from store_builder.commerce.store_config import LookName
from store_builder.commerce.storefront_routes import APPROVED
from store_builder.core.database import Record, StoreChange
from store_builder.core.errors import AppError
from store_builder.jobs.queue import job_running, unfinished_job
from store_builder.own.branding import COLORS, MODEL, changed_brand, own_brand
from store_builder.own.logos import LogoView, view_logo
from store_builder.trust.checking import need_allowed_brief
from store_builder.trust.contact import Contact, keep_contact
from store_builder.workspaces.access import OwnedWorkspace, Workspace, allowance
from store_builder.workspaces.briefs import HOME, BriefContent, Currency
from store_builder.workspaces.briefs import save as save_brief
from store_builder.workspaces.numbers import phone_number

router = APIRouter(prefix="/workspaces/{workspace_id}/own", tags=["own things"])
MOST_WORDS = 80
Next = Literal["business", "products", "selling", "look"]


def _needed_phone(value: str) -> str:
    if not (number := phone_number(value)):
        raise ValueError("Shoppers need a number. Begin with +, like +252 61 2345678.")
    return number


class Business(Strict):
    name: Annotated[Line, Field(min_length=2, max_length=80)]
    what: Annotated[Line, Field(min_length=2, max_length=MOST_WORDS)]
    phone: Annotated[str, Field(max_length=40), AfterValidator(_needed_phone)]
    whatsapp: bool = True
    country: Annotated[Line, Field(min_length=1, max_length=60)] = HOME
    currency: Currency = "USD"
    color: Color | None = None


class Way(Strict):
    way: Literal["own", "idea"]


class BusinessView(Strict):
    name: str
    what: str
    phone: str
    whatsapp: bool
    country: str
    currency: str
    color: str | None  # as shoppers see it. It can be darker than the one that was chosen.


class OwnView(Strict):
    way: Literal["own", "idea"]
    next: Next  # the first step that is not finished
    business: BusinessView
    logo: LogoView | None
    colors: list[str]  # to choose from, without those of the logo
    look: LookName | None
    photos_allowed: bool
    photos_to_ai: bool
    needs_plan: bool  # for the AI, and for publishing


def _what(brief: Record, brand: Record | None) -> str:
    """The few words about what is sold. A whole idea is longer: it stays in the brief as it is,
    and the brand holds the few words (FR-1104)."""
    said = brief.get("description") or ""
    if len(said) <= MOST_WORDS:
        return said
    tagline = brand["tagline"] if brand else ""
    return tagline if len(tagline) <= MOST_WORDS else ""


async def _view(workspace: OwnedWorkspace, request: Request, user: User) -> OwnView:
    store = workspace.store
    share = await allowance(request, user)
    about = await store.about()
    brief = await store.find_one("briefs", {}) or {}
    brand = await latest_brand(store)
    contact = about.get("contact") or {}
    return OwnView(
        way=about.get("way", "idea"),
        next=await _next(workspace, brand),
        business=BusinessView(
            name=brief.get("business_name") or "",
            what=_what(brief, brand),
            phone=contact.get("phone") or "",
            whatsapp=contact.get("whatsapp", True),
            country=brief.get("country") or HOME,
            currency=brief.get("currency") or "USD",
            color=brand["colors"]["primary"] if brand else None,
        ),
        logo=await view_logo(store),
        colors=COLORS,
        look=about.get("look"),
        photos_allowed="photos_allowed" in about,
        photos_to_ai=bool(about.get("photos_to_ai")),
        needs_plan=share is not None and share.needs_plan,
    )


async def _next(workspace: OwnedWorkspace, brand: Record | None) -> Next:
    store = workspace.store
    if brand is None or brand["status"] != "approved":
        return "business"
    if await store.find_one("products", APPROVED) is None:
        return "products"
    selling = await ways(store)
    delivers = selling["areas"] or selling["collect"]["on"]
    return "look" if selling["methods"] and delivers else "selling"


@router.get("")
async def read(workspace: Workspace, request: Request, user: CurrentUser) -> OwnView:
    return await _view(workspace, request, user)


@router.post("/photos-allowed", status_code=204)
async def allow_photos(workspace: Workspace, user: CurrentUser) -> None:
    """The owner may use what they bring in. Asked once for each store, and the day is kept."""
    if "photos_allowed" not in workspace.record["store"]:
        said = {"at": datetime.now(UTC), "user_id": user.id}
        await workspace.store.save_together(StoreChange({"photos_allowed": said}))


class Look(Strict):
    look: LookName


class Shared(Strict):
    wanted: bool


@router.put("/photos-to-ai", status_code=204)
async def share_photos(body: Shared, workspace: Workspace) -> None:
    """The owner has read that photos go to an outside AI service, and wants suggestions, or not
    any more (FR-1116)."""
    since = datetime.now(UTC) if body.wanted else None
    await workspace.store.save_together(StoreChange({"photos_to_ai": since}))


@router.put("/way")
async def change_way(
    body: Way, workspace: Workspace, request: Request, user: CurrentUser
) -> OwnView:
    """Until there is a store. Everything that was entered stays where it is (FR-1104)."""
    store = workspace.store
    if (await store.about()).get("current_version_id"):
        raise AppError(
            409,
            "store_exists",
            "Your store is already created, so its way cannot change.",
            "Everything that it needs is in the menu.",
            work_saved=True,
        )
    if job := await unfinished_job(store):
        raise job_running(job)
    await store.save_together(StoreChange({"way": body.way}))
    return await _view(workspace, request, user)


@router.put("/look")
async def choose_look(
    body: Look, workspace: Workspace, request: Request, user: CurrentUser
) -> OwnView:
    """Shoppers see it with the next version. A design that the AI made later still wins."""
    await workspace.store.save_together(StoreChange({"look": body.look}))
    return await _view(workspace, request, user)


@router.put("/business")
async def save_business(
    body: Business, workspace: Workspace, user: CurrentUser, accounts: Accounts, request: Request
) -> OwnView:
    """Saves the brief, the contact, and the brand. Each one is safe to repeat.

    The brand is approved at once, because all its words are the owner's own.
    """
    store = workspace.store
    if workspace.record["store"].get("way") != "own":
        raise AppError(
            409,
            "other_way",
            "This store began with an idea.",
            "Change its brand on the page “Brand”.",
            work_saved=True,
        )
    before = await store.find_one("briefs", {}) or {}
    kept = {k: before[k] for k in BriefContent.model_fields if before.get(k) is not None}
    old = await latest_brand(store)
    earlier = _what(before, old)
    said = {"business_name": body.name}
    if len(before.get("description") or "") <= MOST_WORDS:
        said["description"] = body.what
    place = {"country": body.country, "currency": body.currency}
    brief = BriefContent.model_validate({**kept, **said, **place})
    await need_allowed_brief(store, brief.model_dump())
    await need_allowed_brief(store, {**brief.model_dump(), "description": body.what})
    await save_brief(brief, workspace)
    profile = (
        changed_brand(
            to_profile(old),
            {**before, "description": earlier},
            body.name,
            body.what,
            body.color,
        )
        if old
        else own_brand(body.name, body.what, body.color)
    )
    await save_own(store, user.id, old, profile, MODEL)
    email = (workspace.record["store"].get("contact") or {}).get("email") or user.email
    contact = Contact(name=body.name, email=email, phone=body.phone, whatsapp=body.whatsapp)
    await keep_contact(contact, store.store_id, request)
    return await _view(workspace, request, user)
