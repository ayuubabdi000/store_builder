"""Sends waiting messages. Runs in the worker, the only program that reaches the internet.

A link is made at the moment of sending. So the database never holds one that can be read, and
the page that asked for it answers the same, whether the account exists or not.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from store_builder.accounts.links import make_link
from store_builder.core.database import AccessData, Record
from store_builder.mail.base import Mail, MailUnavailable
from store_builder.mail.texts import write

logger = logging.getLogger(__name__)
PAUSE = 2.0  # seconds
MOST_TRIES = 5
WITH_LINK = ("confirm", "password", "new_email", "join")


async def send_next(access: AccessData, mail: Mail, home: str) -> bool:
    """Looks at one message. False if none is due."""
    now = datetime.now(UTC)
    message = await access.next_message(now, now + timedelta(minutes=1))
    if message is None:
        return False
    fields = {"message_id": message["_id"], "kind": message["kind"], "attempt": message["tries"]}
    user = await _whom(access, message)
    if user is None:
        await access.drop_message(message["_id"])
        return True
    link = ""
    if message["kind"] in WITH_LINK:
        link = await make_link(access, home, message["kind"], message["email"], user["_id"])
    letter = write(message["kind"], user.get("language", "en"), message["email"], link, home)
    try:
        await mail.send(letter)
    except MailUnavailable as problem:
        logger.warning("message not sent", extra={**fields, "reason": str(problem)})
        if message["tries"] >= MOST_TRIES:
            await access.message_done(message["_id"], "failed")
        return True
    await access.message_done(message["_id"], "sent")
    logger.info("message sent", extra=fields)
    return True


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


async def send_messages(access: AccessData, mail: Mail, home: str, pause: float = PAUSE) -> None:
    """Runs until it is cancelled."""
    while True:
        try:
            while await send_next(access, mail, home):
                pass
        except Exception:
            logger.exception("could not look for messages")
        await asyncio.sleep(pause)
