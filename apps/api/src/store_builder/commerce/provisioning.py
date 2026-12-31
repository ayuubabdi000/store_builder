"""Creates a store from the shared storefront, and updates it (FR-020, FR-021, FR-022).

Nothing here is saved twice. A restarted job finds what it saved before, and a store gets its
first version only while it has none. An update makes a new version, which shoppers see once the
owner publishes it.
"""

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, Request

from store_builder.agents.edit_steps import CHANGES, design_new_store
from store_builder.agents.schemas import Strict
from store_builder.agents.store_builder_agent import arrange_store
from store_builder.commerce.selling import is_real
from store_builder.commerce.store_config import (
    SCHEMA_VERSION,
    Logo,
    LookName,
    Picture,
    Section,
    StoreConfig,
    brand_settings,
    config_problems,
    with_choices,
)
from store_builder.commerce.storefront_routes import APPROVED, SOLD, approved_products
from store_builder.commerce.versions import (
    Files,
    VersionError,
    build_source,
    latest_commit,
    newest_source,
    rebuild,
    version_record,
)
from store_builder.core.config import Settings
from store_builder.core.database import Change, Insert, Record, StoreChange, StoreData
from store_builder.core.errors import AppError
from store_builder.images.jobs import make_with_store, pictures_of_store
from store_builder.images.storage import IMAGES
from store_builder.jobs.kinds import JobKind
from store_builder.jobs.queue import ClaimedJob, JobFailed
from store_builder.own.arranging import arrange_by_rules
from store_builder.own.colors import needs_plate
from store_builder.sandbox.checks import check_store, passed
from store_builder.sandbox.provider import SandboxUnavailable
from store_builder.workspaces.access import Workspace

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}/store", tags=["store"])
Language = Literal["en", "so"]
Needed = Literal["brand", "products"]
MAKE_OWN = "make_own_store"
NEXT = {
    ("brand",): "Approve your brand first.",
    ("products",): "Approve your products first.",
    ("brand", "products"): "Approve your brand and your products first.",
}


class StoreView(Strict):
    created: bool
    version: int | None  # the newest one
    own_design: bool  # false while it has the standard one
    changed: bool  # the brand or pictures are newer than that version
    improved: bool  # Store Builder has newer pages, such as a cart, than that version
    name: str  # from the approved brand, or empty
    products: int  # how many are approved
    needs: list[Needed]  # what the owner still has to approve
    language: Language
    languages: list[Language]  # what it can be. Only approved ones.
    listed: bool  # whether search engines may show it
    can_be_listed: bool  # only a store with real orders
    pictures: int  # places that have none. A new store fills them, and each one costs extra.
    pictures_on: bool  # whether pictures can be made at all
    ai_pictures: int  # how many it shows. They can be wrong, and the page says so.
    way: Literal["own", "idea"]
    look: LookName | None  # a ready-made one that the owner has chosen


class StoreChoices(Strict):
    language: Language
    listed: bool = False


async def approvals_needed(store: StoreData) -> list[Needed]:
    needs: list[Needed] = []
    if await store.find_one("brand_profiles", APPROVED) is None:
        needs.append("brand")
    if await store.find_one("products", SOLD) is None:
        needs.append("products")
    return needs


@router.get("")
async def read(workspace: Workspace, request: Request) -> StoreView:
    store, settings = workspace.store, request.app.state.settings
    about = await store.about()
    brand = await store.find_one("brand_profiles", APPROVED)
    needs = await approvals_needed(store)
    version = await _current_version(store)
    return StoreView(
        created=version is not None,
        version=version["number"] if version else None,
        own_design=bool(version and version["patch"]),
        changed=version is not None and not needs and await _is_older(store, version),
        improved=version is not None and not needs and await _has_newer_pages(store, version),
        name=brand["name"] if brand else "",
        products=len(await approved_products(store)),
        needs=needs,
        language=about.get("language", "en"),
        languages=_languages(settings),
        listed=bool(about.get("listed")),
        can_be_listed=is_real(about),
        pictures=await pictures_of_store(store),
        pictures_on=settings.image_model_provider != "off",
        ai_pictures=await _made_by_ai(store),
        way=about.get("way", "idea"),
        look=about.get("look"),
    )


async def _made_by_ai(store: StoreData) -> int:
    kinds = {"$nin": ["brand", "logo"]}
    shown = {"current": True, "from_supplier": False, "own": {"$ne": True}, "kind": kinds}
    found = await store.aggregate(IMAGES, [{"$match": shown}, {"$project": {"_id": 1}}])
    return len(found)


def _languages(settings: Settings) -> list[Language]:
    return ["en", "so"] if "so" in settings.languages.split(",") else ["en"]


@router.put("/settings")
async def choose(body: StoreChoices, workspace: Workspace, request: Request) -> StoreView:
    """Shoppers see it with the next version, which the owner makes and publishes."""
    if body.language not in _languages(request.app.state.settings):
        raise AppError(
            409,
            "language_not_ready",
            "This language is not ready yet.",
            "Choose another one.",
            work_saved=True,
        )
    if body.listed and not is_real(await workspace.store.about()):
        raise AppError(
            409,
            "only_real_stores",
            "Search engines never show a test store.",
            "Your store can be found by them once it takes real orders.",
            work_saved=True,
        )
    await workspace.store.save_together(StoreChange(body.model_dump()))
    return await read(workspace, request)


async def _current_version(store: StoreData) -> Record | None:
    version_id = (await store.about()).get("current_version_id")
    return await store.find_one("store_versions", {"_id": version_id}) if version_id else None


async def _settings_of(store: StoreData, version: Record) -> StoreConfig:
    config = await store.find_one("store_configs", {"_id": version["config_id"]})
    if config is None:
        raise JobFailed("version_unusable")
    return StoreConfig.model_validate(config["settings"])


async def _logo(store: StoreData, background: str) -> Logo | None:
    here = {"kind": "logo", "current": True}
    found = await store.aggregate(IMAGES, [{"$match": here}, {"$unset": "data"}])
    if not found:
        return None
    one = found[0]
    plate = needs_plate(one["tone"], background)
    return Logo(id=one["_id"], width=one["width"], height=one["height"], plate=plate)


async def _refreshed(store: StoreData, settings: StoreConfig) -> StoreConfig:
    """The same arrangement, with the approved brand and the pictures in use now."""
    record = await store.find_one("brand_profiles", APPROVED)
    if record is None:
        raise JobFailed("not_approved")
    brand = brand_settings(record)
    wanted = {"kind": {"$in": ["hero", "banner"]}, "current": True}
    images = await store.find("store_images", wanted, limit=2)
    pictures = {image["kind"]: Picture(id=image["_id"], alt=image["alt"]) for image in images}
    home = [
        section.model_copy(update={"image": pictures.get(section.type)})
        for section in settings.home
        if section.type != "banner" or "banner" in pictures
    ]
    if "banner" in pictures and len(home) < 5 and all(one.type != "banner" for one in home):
        # Words that the owner approved, so that nothing new has to be written.
        heading = brand.tagline if len(brand.tagline) <= 80 else brand.name
        section = Section(type="banner", heading=heading, image=pictures["banner"])
        home.insert(len(home) - (home[-1].type == "about"), section)
    logo = await _logo(store, brand.colors.background)
    refreshed = settings.model_copy(update={"brand": brand, "home": home, "logo": logo})
    return with_choices(refreshed, await store.about())


async def _is_older(store: StoreData, version: Record) -> bool:
    settings = await _settings_of(store, version)
    now = await _refreshed(store, settings)
    return now != settings or bool(config_problems(now, await approved_products(store)))


async def _has_newer_pages(store: StoreData, version: Record) -> bool:
    """Whether an update would move the store to a newer shared storefront."""
    newest = await latest_commit()
    if version["storefront_commit"] == newest:
        return False
    if not version["patch"]:
        return True
    try:  # a store's own design may need the storefront that it was made for
        settings = (await _settings_of(store, version)).model_dump(mode="json")
        await build_source(newest, settings, version["patch"])
    except VersionError:
        return False
    return True


async def offers_update(store: StoreData) -> bool:
    """Whether the owner can bring a created store up to date."""
    version = await _current_version(store)
    if version is None or await approvals_needed(store):
        return False
    return await _is_older(store, version) or await _has_newer_pages(store, version)


async def _check(store: StoreData) -> None:
    if (await store.about()).get("current_version_id"):
        raise AppError(
            409, "store_exists", "Your store is already created.", "Open it.", work_saved=True
        )
    if needs := await approvals_needed(store):
        raise AppError(
            409,
            "not_approved",
            "Your store cannot be created yet.",
            NEXT[tuple(needs)],
            work_saved=True,
        )


async def _check_update(store: StoreData) -> None:
    version = await _current_version(store)
    if version is None:
        raise AppError(
            409,
            "store_missing",
            "Your store is not created yet.",
            "Create it first.",
            work_saved=True,
        )
    if needs := await approvals_needed(store):
        raise AppError(
            409,
            "not_approved",
            "Your store cannot be updated yet.",
            NEXT[tuple(needs)],
            work_saved=True,
        )
    if not (await _is_older(store, version) or await _has_newer_pages(store, version)):
        raise AppError(
            409,
            "store_up_to_date",
            "Your store already has your newest brand, pictures, and pages.",
            "Open it.",
            work_saved=True,
        )


async def _run(job: ClaimedJob) -> None:
    if (await job.store.about()).get("current_version_id"):
        return  # already saved, just before a restart
    await make_with_store(job)
    await _make_version(job, None)


async def _run_update(job: ClaimedJob) -> None:
    old = await _current_version(job.store)
    if old is None:
        raise JobFailed("version_unusable")
    if old["_id"] != _version_id(job):  # or it was saved just before a restart
        await _make_version(job, old)


async def _run_own(job: ClaimedJob) -> None:
    """Makes the first version, or a newer one. It asks no AI, and makes no picture (FR-1123)."""
    old = await _current_version(job.store)
    if old is None or old["_id"] != _version_id(job):  # or it was saved just before a restart
        await _make_version(job, old)


async def _check_own(store: StoreData) -> None:
    about = await store.about()
    if about.get("way") != "own":
        raise AppError(
            409,
            "other_way",
            "This store began with an idea.",
            "Create it on the page “Your store”.",
            work_saved=True,
        )
    await (_check_update if about.get("current_version_id") else _check)(store)


def _version_id(job: ClaimedJob) -> UUID:
    return uuid5(NAMESPACE_URL, f"{job.id}/version")


async def _make_version(job: ClaimedJob, old: Record | None) -> None:
    patch = old["patch"] if old else ""
    async with job.step("arrange_store"):
        config = await _arrange(job, old)
    try:
        if old:
            commit, files = await newest_source(config["settings"], old["storefront_commit"], patch)
        else:
            commit = await latest_commit()
            files = await build_source(commit, config["settings"], "")
        by_rules = job.kind == MAKE_OWN
        design = None if old or by_rules else await design_new_store(job, commit, config, files)
        if design:  # it passed every check already
            commit, patch = design["storefront_commit"], design["patch"]
            files = await rebuild(job.store, design["_id"])
    except VersionError as problem:
        raise JobFailed("version_unusable") from problem
    if not design:
        async with job.step("check_store"):
            await _check_source(job, files)
    async with job.step("save_store"):
        await _save(job, config, commit, patch, files, old)


async def _arrange(job: ClaimedJob, old: Record | None = None) -> Record:
    """Saved before the checks, so that a restart does not ask the AI again."""
    config_id = uuid5(NAMESPACE_URL, f"{job.id}/config")
    if saved := await job.store.find_one("store_configs", {"_id": config_id}):
        return saved
    before = await _settings_of(job.store, old) if old else None
    settings = await _refreshed(job.store, before) if before else None
    if before and await _speaks_another_language(job.store, before):
        settings = None  # its headings are ours, and not the words of an AI or of the owner (012)
    if settings is None or config_problems(settings, await approved_products(job.store)):
        arranged = await _arranged(job)
        logo = await _logo(job.store, arranged.brand.colors.background)
        arranged = arranged.model_copy(update={"logo": logo})
        settings = with_choices(arranged, await job.store.about())
    earlier = await job.store.find("store_configs", {}, sort=[("revision", -1)], limit=1)
    config: Record = {
        "_id": config_id,
        "job_id": job.id,
        "revision": earlier[0]["revision"] + 1 if earlier else 1,
        "schema_version": SCHEMA_VERSION,
        "settings": settings.model_dump(mode="json"),
        "created_at": datetime.now(UTC),
    }
    await job.insert("store_configs", config)
    return config


async def _speaks_another_language(store: StoreData, before: StoreConfig) -> bool:
    about = await store.about()
    return about.get("way") == "own" and before.language != about.get("language", "en")


async def _arranged(job: ClaimedJob) -> StoreConfig:
    """By the AI, or by fixed rules for an owner who sells already (012, FR-1125)."""
    about = await job.store.about()
    if about.get("way") != "own":
        return await arrange_store(job)
    brand = await job.store.find_one("brand_profiles", APPROVED)
    products = await approved_products(job.store)
    if brand is None or not products:
        raise JobFailed("not_approved")
    wanted = {"kind": {"$in": ["hero", "banner"]}, "current": True}
    images = await job.store.find("store_images", wanted, limit=2)
    return arrange_by_rules(brand, products, images, about.get("language", "en"))


async def _check_source(job: ClaimedJob, files: Files) -> None:
    if job.services.sandboxes is None:
        raise JobFailed("sandbox_unavailable")
    try:
        results = await check_store(job.services.sandboxes, files)
    except SandboxUnavailable as problem:
        logger.warning("no sandbox", extra={**job.log_fields, "reason": str(problem)})
        raise JobFailed("sandbox_unavailable") from problem
    summary = [
        {"name": r.name, "passed": r.passed, "problems": r.problems, "seconds": r.seconds}
        for r in results
    ]
    await job.save_together(Insert("events", [job.event("store.checked", checks=summary)]))
    if not passed(results):
        logger.warning("store failed its checks", extra={**job.log_fields, "checks": summary})
        raise JobFailed("checks_failed")


async def _save(
    job: ClaimedJob,
    config: Record,
    commit: str,
    patch: str,
    files: Files,
    old: Record | None = None,
) -> None:
    products = await approved_products(job.store)
    if not await _still_fits(job.store, config, products):
        raise JobFailed("content_changed")
    version_id = _version_id(job)
    newest = await job.store.find("store_versions", {}, sort=[("number", -1)], limit=1)
    number = newest[0]["number"] + 1 if newest else 1
    version = version_record(
        version_id, number, commit, config["_id"], patch, files, products, job.id
    )
    # A store that is online stays online, with its published version.
    status = {} if old else {"status": "provisioned"}
    await job.save_together(
        StoreChange(
            {"current_version_id": version_id, **status},
            when={"current_version_id": old["_id"] if old else None},
        ),
        Insert("store_versions", [version]),
        Change(CHANGES, {"job_id": job.id, "status": "ready"}, {"$set": {"status": "accepted"}}),
        Insert("events", [job.event("store.created", version=number)]),
    )


async def _still_fits(store: StoreData, config: Record, products: Sequence[Record]) -> bool:
    """The owner may have approved something else during the checks."""
    settings = StoreConfig.model_validate(config["settings"])
    brand = await store.find_one("brand_profiles", APPROVED)
    return (
        brand is not None
        and brand_settings(brand) == settings.brand
        and not config_problems(settings, products)
    )


BUILD_STORE = JobKind(_run, _check, pictures=pictures_of_store)
UPDATE_STORE = JobKind(_run_update, _check_update)
MAKE_OWN_STORE = JobKind(_run_own, _check_own)
