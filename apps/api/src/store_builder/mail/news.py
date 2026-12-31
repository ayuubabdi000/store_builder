"""Newsletters and their readers (013, story 7, FR-1234 to FR-1238).

Two locks keep all of it closed: NEWSLETTERS in the settings, which waits for a lawyer, and the
operator's yes for each store. While one of them is closed, nobody sees anything of it.
"""

import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.agents.schemas import Line, Strict, Text
from store_builder.core.config import Settings
from store_builder.core.database import (
    AccessData,
    ConditionFailed,
    DuplicateRecord,
    Language,
    NewsData,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.mail.base import Letter
from store_builder.mail.frames import Leads, Part, Points, Says, look, plain
from store_builder.mail.orders import THROUGH, brand_of, shop_address
from store_builder.mail.texts import HELLO, NEWS
from store_builder.workspaces.access import OwnedWorkspace, Workspace

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["newsletters"])
MOST_READERS = 2_000
MOST_A_MONTH = 4
MONTH = timedelta(days=30)
ASKED_LASTS = timedelta(days=7)
WORDS_VERSION = "1"  # of the tick in the order form. A new text needs a new number.
PLACE = "/-/news/"  # below the address of a store


def is_open(settings: Settings, store: Record) -> bool:
    """Both locks, and an email service."""
    allowed = store.get("news") == "allowed"
    return settings.newsletters == "on" and settings.mail_provider != "off" and allowed


async def ask_reader(store: StoreData, email: str, language: Language) -> None:
    """Somebody has ticked the box. They get one email, and nothing else before they confirm."""
    now, email = datetime.now(UTC), email.strip().lower()
    if await store.find_one("readers", {"email": email}):
        return  # they read already, or an email is on its way
    listed = await store.aggregate("readers", [{"$count": "n"}])
    if listed and listed[0]["n"] >= MOST_READERS:
        return
    reader: Record = {
        "_id": uuid4(),
        "email": email,
        "state": "asked",
        "asked_at": now,
        "over_at": now + ASKED_LASTS,
        "words": f"{WORDS_VERSION}/{language}",
        "stop_key": secrets.token_hex(16),
    }
    try:
        await store.insert("readers", reader)
    except DuplicateRecord:
        return
    await store.tell_reader("news_confirm", reader["_id"])


async def news_mail(access: AccessData, message: Record, settings: Settings) -> Letter | None:
    """None if this person left, the owner stopped it, or a lock was closed meanwhile."""
    found = await access.news.for_reader(message)
    if found is None or not is_open(settings, found["store"]):
        return None
    reader, news = found["reader"], found["news"]
    language: Language = "so" if reader["words"].endswith("/so") else "en"
    words, name = NEWS[language], found["name"]
    shop = shop_address(settings, found["public_name"])
    leave = f"{shop}{PLACE}{reader['stop_key']}"
    parts: list[Part]
    if message["kind"] == "news_confirm":
        if reader["state"] != "asked":
            return None
        subject = words["confirm_subject"].format(store=name)
        asks = Says(words["confirm"].format(store=name))
        parts = [Says(HELLO[language]), asks, Leads(words["yes"], leave), Says(words["ignore"])]
        news_id = ""
    else:
        if reader["state"] != "reads" or news is None or news["state"] == "stopped":
            return None
        subject = f"{name}: {news['subject']}"
        # The owner's words, and never a link of theirs. The button leads to the store.
        parts = [Says(one) for one in news["text"].split("\n\n") if one.strip()]
        why = words["why"].format(store=name)
        parts += [
            Leads(words["visit"], f"{shop}/"),
            Says(why),
            Points(words["leave"].format(link=leave), shop),
        ]
        news_id = f"{found['store']['_id']}.news.store-builder"
    sender = THROUGH[language].format(store=name)
    return Letter(
        reader["email"],
        subject,
        f"{plain(parts)}\n{name}\n",
        look(parts, brand_of(settings, found), language, subject, sender),
        sender=sender,
        answers_to=(found["store"].get("contact") or {}).get("email", ""),
        news=news_id,
    )


class Draft(Strict):
    subject: Annotated[Line, Field(min_length=1, max_length=120)]
    text: Annotated[Text, Field(min_length=1, max_length=3000)]


class NewsView(Strict):
    id: UUID
    subject: str
    text: str
    state: Literal["draft", "sending", "sent", "stopped"]
    to: int
    arrived: int
    spam: int
    waiting: int
    sent_at: datetime | None


class NewsPage(Strict):
    readers: int
    left: int  # how many may still be sent in these 30 days
    days: int  # how long sending to all readers takes, because of the daily amount
    newsletters: list[NewsView]


class ReaderView(Strict):
    id: UUID
    email: str
    since: datetime


def _data(request: Request) -> NewsData:
    found: NewsData = request.app.state.news
    return found


def _need_open(workspace: OwnedWorkspace, request: Request) -> StoreData:
    if workspace.helper is not None or not is_open(
        request.app.state.settings, workspace.record["store"]
    ):
        raise not_found()
    return workspace.store


async def _count(store: StoreData) -> int:
    found = await store.aggregate("readers", [{"$match": {"state": "reads"}}, {"$count": "n"}])
    return int(found[0]["n"]) if found else 0


async def _sent_lately(store: StoreData) -> int:
    since = {"sent_at": {"$gt": datetime.now(UTC) - MONTH}}
    return len(await store.find("newsletters", since, limit=MOST_A_MONTH * 3))


async def _page(store: StoreData, request: Request) -> NewsPage:
    settings: Settings = request.app.state.settings
    found = await store.find("newsletters", {}, sort=[("created_at", -1)], limit=100)
    waiting = await _data(request).waiting([one["_id"] for one in found])
    readers = await _count(store)
    a_day = settings.mail_limits[0] // 2  # never more than half of the day's emails
    return NewsPage(
        readers=readers,
        left=max(0, MOST_A_MONTH - await _sent_lately(store)),
        days=-(-readers // a_day) if a_day else 1,
        newsletters=[
            NewsView(
                id=one["_id"],
                subject=one["subject"],
                text=one["text"],
                state="sent"
                if one["state"] == "sending" and not waiting.get(one["_id"])
                else one["state"],
                to=one.get("to", 0),
                arrived=one.get("arrived", 0),
                spam=one.get("spam", 0),
                waiting=waiting.get(one["_id"], 0),
                sent_at=one.get("sent_at"),
            )
            for one in found
        ],
    )


@router.get("/newsletters")
async def read(workspace: Workspace, request: Request) -> NewsPage:
    return await _page(_need_open(workspace, request), request)


@router.post("/newsletters", status_code=201)
async def write(body: Draft, workspace: Workspace, request: Request) -> NewsPage:
    store, now = _need_open(workspace, request), datetime.now(UTC)
    new = {"_id": uuid4(), **body.model_dump(), "state": "draft", "created_at": now}
    await store.insert("newsletters", {**new, "updated_at": now})
    return await _page(store, request)


@router.put("/newsletters/{news_id}")
async def change(news_id: UUID, body: Draft, workspace: Workspace, request: Request) -> NewsPage:
    store = _need_open(workspace, request)
    fields = {**body.model_dump(), "updated_at": datetime.now(UTC)}
    draft = {"_id": news_id, "state": "draft"}
    if await store.update_one("newsletters", draft, {"$set": fields}) is None:
        raise not_found()
    return await _page(store, request)


@router.delete("/newsletters/{news_id}")
async def remove(news_id: UUID, workspace: Workspace, request: Request) -> NewsPage:
    """A draft goes away. One that is being sent stops, and what went out stays out."""
    store = _need_open(workspace, request)
    if not await store.delete("newsletters", {"_id": news_id, "state": "draft"}):
        stop = {"$set": {"state": "stopped", "updated_at": datetime.now(UTC)}}
        if (
            await store.update_one("newsletters", {"_id": news_id, "state": "sending"}, stop)
            is None
        ):
            raise not_found()
        await _data(request).drop_waiting(news_id)
    return await _page(store, request)


@router.post("/newsletters/{news_id}/send")
async def send(news_id: UUID, workspace: Workspace, request: Request) -> NewsPage:
    store = _need_open(workspace, request)
    if await _sent_lately(store) >= MOST_A_MONTH:
        raise AppError(
            409,
            "too_many_newsletters",
            f"A store can send at most {MOST_A_MONTH} newsletters in 30 days.",
            "Wait some days. Your draft is saved.",
            work_saved=True,
        )
    readers = await store.find("readers", {"state": "reads"}, limit=MOST_READERS)
    if not readers:
        raise AppError(
            409,
            "no_readers",
            "Nobody reads your newsletters yet.",
            "Shoppers can choose them when they order.",
            work_saved=True,
        )
    try:
        await _data(request).send(store.store_id, news_id, [one["_id"] for one in readers])
    except ConditionFailed:
        raise not_found() from None  # it is no draft any more
    logger.info("newsletter", extra={"store_id": store.store_id, "readers": len(readers)})
    return await _page(store, request)


@router.get("/readers")
async def readers(workspace: Workspace, request: Request) -> list[ReaderView]:
    store = _need_open(workspace, request)
    found = await store.find(
        "readers", {"state": "reads"}, sort=[("agreed_at", -1)], limit=MOST_READERS
    )
    return [ReaderView(id=o["_id"], email=o["email"], since=o["agreed_at"]) for o in found]


@router.delete("/readers/{reader_id}", status_code=204)
async def end_reader(reader_id: UUID, workspace: Workspace, request: Request) -> None:
    store = _need_open(workspace, request)
    if not await store.delete("readers", {"_id": reader_id}):
        raise not_found()
