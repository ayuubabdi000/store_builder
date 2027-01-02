"""Reading, editing, and approving a store's brand (FR-013 to FR-015).

A saved version is never edited. Every change adds a new one, so an approval always belongs to
exactly what the owner saw.
"""

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Response

from store_builder.agents.brand import FONTS, look_problems
from store_builder.agents.schemas import BrandProfile, BrandText, Colors, Name, Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.brand_pdf import brand_pdf
from store_builder.core.database import (
    ConditionFailed,
    DuplicateRecord,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.core.events import new_event
from store_builder.jobs.queue import ClaimedJob, job_running, unfinished_job
from store_builder.models_gateway.stand_in import NAME as STAND_IN
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.service import NO_NAME

router = APIRouter(prefix="/workspaces/{workspace_id}/brand", tags=["brand"])
MAKES_BRANDS = ("create_store", "create_brand")
OLD_DRAFTS: tuple[Record, Record] = ({"status": "draft"}, {"$set": {"status": "replaced"}})


class Content(BrandText):
    """Everything an owner may edit."""

    colors: Colors
    font: Name


class Edit(Content):
    revision: int  # the one on screen, so that a newer brand is never overwritten


class Approval(Strict):
    revision: int


class BrandView(Content):
    revision: int
    approved: bool
    earlier_approved: bool  # an older version is approved, and stays so until this one is
    is_example: bool  # written by the stand-in, not by AI
    style_words: list[str]
    reason: str
    fonts: list[str]  # the ones an owner can choose


async def latest_brand(store: StoreData) -> Record | None:
    found = await store.find("brand_profiles", {}, sort=[("revision", -1)], limit=1)
    return found[0] if found else None


def to_profile(record: Record) -> BrandProfile:
    details = record["details"]
    return BrandProfile.model_validate(
        {
            **{key: record[key] for key in ("name", "tagline", "description")},
            "voice": record["tone"],
            "look": {
                "colors": record["colors"],
                "font": record["font"],
                "style_words": details["style_words"],
            },
            "reason": details["reason"],
        }
    )


def _content(record: Record) -> dict[str, Any]:
    same = {key: record[key] for key in ("name", "tagline", "description", "colors", "font")}
    return {**same, "voice": record["tone"]}


async def _view(store: StoreData, record: Record) -> BrandView:
    approved = record["status"] == "approved"
    earlier = None if approved else await store.find_one("brand_profiles", {"status": "approved"})
    return BrandView(
        **_content(record),
        revision=record["revision"],
        approved=approved,
        earlier_approved=earlier is not None,
        is_example=record["details"]["model"] == STAND_IN,
        style_words=record["details"]["style_words"],
        reason=record["details"]["reason"],
        fonts=list(FONTS),
    )


def _draft(brand_id: UUID, revision: int, profile: BrandProfile, model: str) -> Record:
    colors = {name: color.lower() for name, color in profile.look.colors.model_dump().items()}
    return {
        "_id": brand_id,
        "revision": revision,
        "status": "draft",
        "name": profile.name,
        "tagline": profile.tagline,
        "description": profile.description,
        "tone": profile.voice.model_dump(),
        "colors": colors,
        "font": profile.look.font,
        "details": {
            "style_words": profile.look.style_words,
            "reason": profile.reason,
            "model": model,
        },
        "created_at": datetime.now(UTC),
    }


async def save_generated(job: ClaimedJob, brand_id: UUID, profile: BrandProfile) -> None:
    """Saves the agent's brand as a draft. Safe to repeat."""
    if await job.store.find_one("brand_profiles", {"_id": brand_id}):
        return  # already saved, just before a restart
    latest = await latest_brand(job.store)
    revision = latest["revision"] + 1 if latest else 1
    draft = _draft(brand_id, revision, profile, job.services.model.name)
    await job.insert("brand_profiles", draft, first=OLD_DRAFTS)
    await job.store.rename(profile.name, {NO_NAME, latest["name"] if latest else NO_NAME})


async def save_own(
    store: StoreData, user_id: UUID, old: Record | None, profile: BrandProfile, model: str
) -> None:
    """A brand of which every word is the owner's, so it is approved at once (012, FR-1110)."""
    if old is not None:
        old = await _current(store, old["revision"])
        model = old["details"]["model"]
    brand = _draft(uuid4(), old["revision"] + 1 if old else 1, profile, model)
    if old is None or _content(brand) != _content(old):
        try:
            await store.insert("brand_profiles", brand, first=OLD_DRAFTS)
        except DuplicateRecord:
            raise _changed() from None
        await store.rename(profile.name, {NO_NAME, old["name"] if old else NO_NAME})
    else:
        brand = old
    if brand["status"] == "draft":
        await _approve(store, user_id, brand)


def _changed() -> AppError:
    return AppError(
        409,
        "brand_changed",
        "The brand changed since you opened it.",
        "Refresh the page and check it again.",
        work_saved=True,
    )


async def _current(store: StoreData, revision: int) -> Record:
    job = await unfinished_job(store)
    if job and job["kind"] in MAKES_BRANDS:
        raise job_running(job)
    latest = await latest_brand(store)
    if latest is None:
        raise not_found()
    if latest["revision"] != revision:
        raise _changed()
    return latest


@router.get("")
async def read(workspace: Workspace) -> BrandView | None:
    latest = await latest_brand(workspace.store)
    return await _view(workspace.store, latest) if latest else None


@router.put("")
async def edit(body: Edit, workspace: Workspace) -> BrandView:
    store = workspace.store
    old = await _current(store, body.revision)
    problems = look_problems(body.colors.model_dump(), body.font)
    if problems:
        raise AppError(
            422,
            "brand_invalid",
            "The brand needs fixing.",
            "Correct the marked parts and save again.",
            fields={k if k == "font" else f"colors.{k}": text for k, text in problems.items()},
        )
    before = to_profile(old)
    profile = BrandProfile(
        name=body.name,
        tagline=body.tagline,
        description=body.description,
        voice=body.voice,
        look=before.look.model_copy(update={"colors": body.colors, "font": body.font}),
        reason=before.reason,
    )
    new = _draft(uuid4(), body.revision + 1, profile, old["details"]["model"])
    if _content(new) == _content(old):
        return await _view(store, old)  # nothing changed, so an approval still holds
    try:
        await store.insert("brand_profiles", new, first=OLD_DRAFTS)
    except DuplicateRecord:
        raise _changed() from None
    await store.rename(new["name"], {NO_NAME, old["name"]})
    return await _view(store, new)


@router.post("/pdf")
async def as_pdf(workspace: Workspace) -> Response:
    """The newest brand, as the page shows it. It is made now, and not kept."""
    brand = await latest_brand(workspace.store)
    if brand is None:
        raise not_found()
    logo = await workspace.store.find_one("store_images", {"kind": "logo", "current": True})
    file = await asyncio.to_thread(brand_pdf, brand, bytes(logo["data"]) if logo else None)
    headers = {"Content-Disposition": 'attachment; filename="brand.pdf"'}
    return Response(file, media_type="application/pdf", headers=headers)


@router.post("/approve")
async def approve(body: Approval, workspace: Workspace, user: CurrentUser) -> BrandView:
    """Records the approval, then replaces the approved brand. Each part is safe to repeat."""
    store = workspace.store
    brand = await _approve(store, user.id, await _current(store, body.revision))
    return await _view(store, brand)


async def _approve(store: StoreData, user_id: UUID, brand: Record) -> Record:
    approval = {
        "_id": uuid4(),
        "user_id": user_id,
        "subject_type": "brand",
        "subject_id": brand["_id"],
        "decision": "approved",
        "created_at": datetime.now(UTC),
    }
    event = new_event(
        "approval.recorded", user_id=user_id, subject_type="brand", subject_id=brand["_id"]
    )
    try:
        await store.insert("approvals", approval, event=event)
    except DuplicateRecord:
        pass  # approved by an earlier click
    return await _make_current(store, brand) if brand["status"] == "draft" else brand


async def _make_current(store: StoreData, brand: Record) -> Record:
    earlier = await store.find_one("brand_profiles", {"status": "approved"})
    retire = (
        ("brand_profiles", {"_id": earlier["_id"], "status": "approved"}, OLD_DRAFTS[1])
        if earlier
        else None
    )
    try:
        approved = await store.update_one(
            "brand_profiles",
            {"_id": brand["_id"], "status": "draft"},
            {"$set": {"status": "approved"}},
            only_with=retire,
        )
    except (ConditionFailed, DuplicateRecord):
        approved = None
    # Another click may have done the same thing first.
    approved = approved or await store.find_one(
        "brand_profiles", {"_id": brand["_id"], "status": "approved"}
    )
    if approved is None:
        raise _changed()
    return approved
