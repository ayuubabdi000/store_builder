"""Emails for owners and helpers about their store (013, FR-1209 to FR-1210).

They hold nothing about the shopper: no name, number, address, or payment number. Those are behind
the link, after signing in. Everything is read at the moment of sending, so it is what is true then.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta, timezone

from store_builder.commerce.overview import overview_of
from store_builder.commerce.stock import levels
from store_builder.commerce.visitor_routes import visitors_of
from store_builder.core.config import Settings
from store_builder.core.database import AccessData, Language, MailChoiceData, Record, StoreData
from store_builder.mail.base import Letter
from store_builder.mail.frames import Brand, Leads, Lists, Part, Points, Says, look, plain
from store_builder.mail.kinds import Choice
from store_builder.mail.texts import HELLO, ORDERS, STOCK, STOP, WEEK
from store_builder.shopping.looks import money

logger = logging.getLogger(__name__)
MOST_LINES = 40
ZONE = "Africa/Mogadishu"  # where the owners are
THERE = timezone(timedelta(hours=3))  # the same. Its clocks never change.
WEEK_BEGINS = 5  # in UTC
Said = tuple[str, list[Part]]  # the subject, and the parts of the email


async def order_mail(access: AccessData, message: Record, settings: Settings) -> Letter | None:
    """None if this person gets it no more, or there is nothing to say."""
    about = await access.orders_for(message)
    if about is None or not about["orders"]:
        return None
    words = ORDERS[about["language"]]
    path = f"{settings.workspace_origin}/workspaces/{about['workspace_id']}/orders"
    many = message["kind"] == "new_orders"
    subject, parts = (_many if many else _one)(words, about["name"], about["orders"], path)
    return _letter(about, settings.workspace_origin, subject, parts, words["end"], "orders")


def _letter(
    about: Record, home: str, subject: str, parts: list[Part], end: str, what: Choice
) -> Letter:
    """With the link that switches these emails off, and nothing else (FR-1225)."""
    language: Language = about["language"]
    stop = f"{home}/emails/stop#{about['stop_key']}.{what}"
    parts = [
        Says(HELLO[language]),
        *parts,
        Says(end.format(store=about["name"])),
        Points(STOP[language].format(link=stop), home),
    ]
    shown = look(parts, Brand("Store Builder"), language, subject)
    return Letter(about["email"], subject, f"{plain(parts)}\nStore Builder\n", shown)


async def stock_mail(
    access: AccessData, message: Record, settings: Settings, now: datetime
) -> Letter | None:
    """Only what is newly low or sold out. The others who work with it get the same on this day."""
    about = await access.person_of(message, "stock")
    if about is None:
        return None
    store: StoreData = about["store"]
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    before = {one["product_id"]: one for one in about["stock_told"]}
    told: list[Record] = []
    fresh = []
    for product, few in await levels(store):
        level = "sold_out" if any(pieces == 0 for _, pieces in few) else "low"
        known = before.get(product["_id"])
        if known is None or known["level"] not in (level, "sold_out"):
            known = {"product_id": product["_id"], "level": level, "day": today}
        if known["day"] == today:
            fresh.append((product, few))
        told.append(known)
    if told != about["stock_told"]:  # what was filled up is told again the next time
        await access.told_stock(store.store_id, told[:100])
    if not fresh:
        return None
    words = STOCK[about["language"]]
    lines = []
    for product, few in fresh[:MOST_LINES]:
        names = {
            one["id"]: ", ".join(one["choices"].values()) for one in product.get("variants", [])
        }
        for version, pieces in few:
            name = f"{product['name']}, {names[version]}" if version in names else product["name"]
            lines.append((name, words["left"].format(count=pieces) if pieces else words["out"]))
    key = "one" if len(fresh) == 1 else "more"
    subject = words[key].format(store=about["name"], count=len(fresh))
    link = f"{settings.workspace_origin}/workspaces/{about['workspace_id']}/stock"
    parts: list[Part] = [Says(words["text"]), Lists("", lines), Leads(words["look"], link)]
    return _letter(about, settings.workspace_origin, subject, parts, words["end"], "stock")


async def week_mail(
    access: AccessData, message: Record, settings: Settings, now: datetime
) -> Letter | None:
    """The seven days before this Monday, with the numbers of the dashboard. Never a day late."""
    monday = message["once"].rpartition("/")[2]
    about = await access.person_of(message, "week")
    if about is None or f"{now:%Y%m%d}" != monday:
        return None
    store: StoreData = about["store"]
    # The end of Sunday, where the owners are.
    midnight = now.astimezone(THERE).replace(hour=0, minute=0, second=0, microsecond=0)
    sunday = midnight.astimezone(UTC) - timedelta(milliseconds=1)
    seen = await overview_of(store, 7, ZONE, sunday)
    last = (midnight - timedelta(days=1)).date()
    came = await visitors_of(store, 7, last)
    earlier = await visitors_of(store, 7, last - timedelta(days=7))
    if not (seen.orders.now or came.visitors):
        return None  # a quiet week needs no email
    words, currency = WEEK[about["language"]], seen.currency or "USD"

    def beside(value: str, before: str) -> str:
        return words["before"].format(value=value, before=before)

    lines = [
        (words["orders"], beside(str(seen.orders.now), str(seen.orders.before))),
        (
            words["sales"],
            beside(money(seen.sales.now, currency), money(seen.sales.before, currency)),
        ),
        (words["visitors"], beside(str(came.visitors), str(earlier.visitors))),
    ]
    if seen.best_sellers:
        best = seen.best_sellers[0]
        lines.append((words["best"], f"{best.name}, {best.pieces}"))
    link = f"{settings.workspace_origin}/workspaces/{about['workspace_id']}/overview"
    parts: list[Part] = [
        *([Says(words["tests"])] if seen.tests else []),
        Lists(words["title"], lines),
        Leads(words["look"], link),
    ]
    subject = words["subject"].format(store=about["name"])
    return _letter(about, settings.workspace_origin, subject, parts, words["end"], "week")


async def begin_weeks(data: MailChoiceData, pause: float = 600) -> None:
    """Runs in the worker until it is cancelled. Mondays from 8:00 in Mogadishu on."""
    while True:
        now = datetime.now(UTC)
        try:
            if (
                now.weekday() == 0
                and now.hour >= WEEK_BEGINS
                and (n := await data.ask_for_the_week(now))
            ):
                logger.info("weeks are told", extra={"people": n})
        except Exception:
            logger.exception("could not begin the week")
        await asyncio.sleep(pause)


def _one(words: dict[str, str], store: str, orders: list[Record], path: str) -> Said:
    order = orders[0]
    total = money(order["total_minor"], order["currency"])
    lines = [_line(item) for item in order["items"][:MOST_LINES]]
    if order["step"] == "canceled":
        how = words["canceled"]
    elif order["payment"]["kind"] == "cash":
        how = words["cash"]
    else:
        how = words["direct"].format(service=order["payment"]["service"])
    parts: list[Part] = [
        Says(words["one"].format(number=order["number"])),
        Says("\n".join(lines)),
        Says(words["total"].format(total=total)),
        Says(how),
        Leads(words["look"], f"{path}/{order['number']}"),
    ]
    subject = words["subject"].format(store=store, number=order["number"], total=total)
    return subject, parts


def _line(item: Record) -> str:
    version = f", {item['variant_label']}" if item["variant_label"] else ""
    return f"{item['quantity']} x {item['product_name']}{version}"


def _many(words: dict[str, str], store: str, orders: list[Record], path: str) -> Said:
    lines = [
        words["line"].format(number=one["number"], total=money(one["total_minor"], one["currency"]))
        for one in orders[:MOST_LINES]
    ]
    parts: list[Part] = [Says(words["many"]), Says("\n".join(lines)), Leads(words["look"], path)]
    key = "one_more" if len(orders) == 1 else "more"
    return words[key].format(store=store, count=len(orders)), parts
