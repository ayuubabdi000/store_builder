"""Sends waiting messages. Runs in the worker, the only program that reaches the internet.

A link is made at the moment of sending. So the database never holds one that can be read, and
the page that asked for it answers the same, whether the account exists or not.

Nothing is sent twice, and nothing gets lost quietly (013, FR-1203 to FR-1205, FR-1242).
"""

import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from store_builder.accounts.links import make_link
from store_builder.core.config import Settings
from store_builder.core.database import AccessData, MailData, Record
from store_builder.mail.amounts import Amount, highest_rank, least
from store_builder.mail.base import Letter, Mail, MailPaused, MailRefused, MailUnavailable
from store_builder.mail.news import news_mail
from store_builder.mail.orders import order_letter
from store_builder.mail.owners import order_mail, stock_mail, week_mail
from store_builder.mail.texts import write

logger = logging.getLogger(__name__)
PAUSE = 2.0  # seconds
TRIED = timedelta(days=3)
NEWS_TRIED = timedelta(days=40)  # a list can take many days, because it gets half of each
# The service knows a number for 24 hours. After that, a second try could arrive twice.
KNOWN = timedelta(hours=23)
CLAIM = timedelta(minutes=5)  # if this program stops while it sends
WARN = 80  # percent
PAUSES = (1, 5, 30)  # minutes. Then each hour.
MOST_ABOUT_ORDERS = 50  # a day, to one address
WITH_LINK = ("confirm", "password", "new_email", "join", "delete_store")
WHEN_GONE = ("store_gone", "gone_for_operator")  # only once the store is deleted
SOON = timedelta(seconds=20)


async def send_next(access: AccessData, mail: Mail, settings: Settings) -> bool:
    """Looks at one message. False if none is due, or none may go now."""
    now = datetime.now(UTC)
    state = await access.mail.state()
    urgent = await _least_urgent(access.mail, state, settings, now)
    if not urgent:
        return False
    message = await access.next_message(now, now + CLAIM, urgent)
    if message is None:
        return False
    fields = {"message_id": message["_id"], "kind": message["kind"], "attempt": message["tries"]}
    if over := _too_late(message, mail, now):
        await _finish(access, message, over, now)
        logger.warning("message given up", extra={**fields, "reason": over})
        return True
    if message["kind"] == "order_step":
        about = await access.order_of(message, now, MOST_ABOUT_ORDERS)
        letter = order_letter(settings, about, message["step"]) if about else None
    elif message["kind"] in ("new_order", "new_orders"):
        letter = await order_mail(access, message, settings)
    elif message["kind"] in ("news", "news_confirm"):
        letter = await news_mail(access, message, settings)
    elif message["kind"] == "stock":
        letter = await stock_mail(access, message, settings, now)
    elif message["kind"] == "week":
        letter = await week_mail(access, message, settings, now)
    elif message["kind"] in WHEN_GONE:
        entry = await access.deletion_of(message["on_store"])
        if entry and entry["state"] == "waiting":
            await access.try_again(message, now + SOON, unclear=False, counted=False)
            return True
        gone = entry is not None and entry["state"] == "finished"
        letter = await _to_owner(access, message, settings.workspace_origin) if gone else None
    else:
        letter = await _to_owner(access, message, settings.workspace_origin)
    if letter is None:
        await access.drop_message(message["_id"])
        return True
    if await access.silent.about(letter.to):
        await _finish(access, message, "failed", now, letter.to)
        logger.info("message held back", extra=fields)  # its address does not work
        return True
    letter = replace(letter, kind=message["kind"], number=message["_id"])
    try:
        left = await mail.send(letter)
    except MailPaused as problem:
        await access.try_again(message, now, unclear=False, counted=False)
        await access.mail.pause(problem.until, now, wrong=problem.wrong)
        logger.warning("no message can be sent", extra={**fields, "reason": str(problem)})
        return False
    except MailRefused as problem:
        await _finish(access, message, "failed", now, letter.to)
        if problem.address:
            await access.silent.mark(letter.to, "refused", now)
        logger.warning("message refused", extra={**fields, "reason": str(problem)})
        return True
    except MailUnavailable as problem:
        logger.warning("message not sent", extra={**fields, "reason": str(problem)})
        if problem.maybe and not mail.safe_to_repeat:
            await _finish(access, message, "unknown", now, letter.to)
        else:
            at = now + _pause(message["tries"], problem.after)
            await access.try_again(message, at, unclear=problem.maybe)
        return True
    await _finish(access, message, "sent", now, letter.to)
    if "wait_until" in state or "wrong_since" in state:
        await access.mail.works()
    await access.mail.heard((one.span, one.limit, one.left, one.until) for one in left)
    logger.info("message sent", extra=fields)
    await _warn(access, settings, now)
    return True


async def _least_urgent(mail: MailData, state: Record, settings: Settings, now: datetime) -> int:
    """Up to which rank messages may go out now. 0 is none."""
    if "wait_until" in state and state["wait_until"] > now:
        return 0
    per_day, per_month = settings.mail_limits
    used_day, used_month = await mail.used(now) if per_day or per_month else (0, 0)

    def theirs(span: str) -> Amount | None:
        until = state.get(f"{span}_until")
        if until is None or until <= now:
            return None
        return Amount(state[f"{span}_limit"], state[f"{span}_left"])

    day = Amount(per_day, per_day - used_day) if per_day else None
    month = Amount(per_month, per_month - used_month) if per_month else None
    if settings.mail_provider != "lettr":
        return highest_rank((None, None), None)
    return highest_rank((theirs("hour"), least(day, theirs("day"))), least(month, theirs("month")))


def _too_late(message: Record, mail: Mail, now: datetime) -> str:
    """How it ends without another try, or nothing."""
    unclear = message.get("unclear_since")
    if unclear and (not mail.safe_to_repeat or now - unclear >= KNOWN):
        return "unknown"
    if now - message["created_at"] >= (NEWS_TRIED if message["kind"] == "news" else TRIED):
        return "unknown" if unclear else "failed"
    return ""


def _pause(tries: int, wanted: float | None) -> timedelta:
    pause = timedelta(minutes=PAUSES[tries - 1] if tries <= len(PAUSES) else 60)
    if wanted is None:
        return pause
    return min(timedelta(seconds=wanted), timedelta(hours=1))


async def _warn(access: AccessData, settings: Settings, now: datetime) -> None:
    """One email to the operator when most of a day's or a month's amount is used (FR-1222)."""
    per_day, per_month = settings.mail_limits
    if not (per_day or per_month):
        return
    used_day, used_month = await access.mail.used(now)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day = today if per_day and used_day * 100 >= per_day * WARN else None
    month = today.replace(day=1) if per_month and used_month * 100 >= per_month * WARN else None
    if not (day or month) or not await access.mail.warn(day, month):
        return
    email = settings.operator_account.strip().lower()
    operator = await access.user({"email": email}) if email else None
    if operator:
        await access.tell("amount_low", email, operator["_id"])


async def _finish(
    access: AccessData, message: Record, state: str, now: datetime, to: str = ""
) -> None:
    await access.message_done(message["_id"], state, to)
    await access.mail.count(message["kind"], state, now)


async def give_up_old(access: AccessData, now: datetime) -> int:
    """Those that waited 3 days, also while nothing can be sent."""
    done = 0
    while message := await access.give_up(now - TRIED, now - NEWS_TRIED, now):
        await access.mail.count(message["kind"], message["state"], now)
        done += 1
    if done:
        logger.warning("messages given up", extra={"messages": done})
    return done


async def _to_owner(access: AccessData, message: Record, home: str) -> Letter | None:
    user = await _whom(access, message)
    if user is None:
        return None
    kind, store = message["kind"], message.get("on_store")
    name = await access.store_name(store) if store and kind not in WHEN_GONE else ""
    if name is None:
        return None  # there is nothing left to delete
    link = ""
    if kind in WITH_LINK:
        link = await make_link(
            access, home, kind, message["email"], user["_id"], message["_id"], store
        )
    more = {"name": name, "number": str(store or "")}
    return write(kind, user.get("language", "en"), message["email"], link, home, **more)


async def _whom(access: AccessData, message: Record) -> Record | None:
    """The person it is for, or None if it makes no sense any more."""
    kind, email = message["kind"], message["email"]
    if "user_id" not in message:
        return await access.user({"email": email})
    user = await access.user({"_id": message["user_id"]})
    if user is None:
        return None
    if kind == "confirm" and (user["email"] != email or user.get("confirmed_at")):
        return None
    if kind == "join" and not user.get("waiting"):
        return None
    if kind == "new_email" and await access.user({"email": email, "waiting": {"$ne": True}}):
        return None  # somebody has it already
    return user


async def send_messages(
    access: AccessData, mail: Mail, settings: Settings, pause: float = PAUSE
) -> None:
    """Runs until it is cancelled."""
    while True:
        try:
            await give_up_old(access, datetime.now(UTC))
            if await send_next(access, mail, settings):
                await asyncio.sleep(mail.gap)
                continue
        except Exception:
            logger.exception("could not look for messages")
        await asyncio.sleep(pause)
