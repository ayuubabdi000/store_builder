"""The day on which credits begin, and what happens to owners from before (008, FR-715).

Nothing changes for anybody before that day, and until then the operator can move or stop it.
"""

import asyncio
import logging
from datetime import UTC, date, datetime, time, timedelta

from store_builder.core.config import Settings
from store_builder.core.database import AccessData, CreditData
from store_builder.usage.limits import NORMAL

logger = logging.getLogger(__name__)
NOTICE = timedelta(days=30)
TELL = (30, 7, 1)  # days before
PAUSE = 3600.0


def begin_of(day: date) -> datetime:
    return datetime.combine(day, time(), UTC)


def earliest(now: datetime) -> date:
    """The first day whose beginning is at least 30 days away."""
    day = (now + NOTICE).date()
    return day if begin_of(day) >= now + NOTICE else day + timedelta(days=1)


def message_due(begins: datetime, now: datetime) -> int | None:
    """One message is enough, also after the server was off for a while."""
    due = [days for days in TELL if begins - now <= timedelta(days=days)]
    return min(due) if due and now < begins else None


async def look(data: CreditData, settings: Settings, now: datetime) -> dict[str, int]:
    """Safe to repeat. AI work needs a plan from the first second, also before this has looked."""
    begins = await data.begins()
    told = begun = credited = 0
    if begins is None:
        return {"told": told, "begun": begun, "credited": credited}
    boss = settings.operator_account.strip().lower()
    days = message_due(begins, now)
    for user in await data.owners_since(min(begins, now), boss):
        if now >= begins:
            if "plan" not in user:
                begun += await data.begin_before(user["_id"], begins, NORMAL)
            elif user["plan"]["paid_until"] > now and "credits" not in user["plan"]:
                credited += await data.credit_old_plan(user["_id"], begins, now)
        elif days and settings.mail_provider != "off":
            if await data.tell_day(user["_id"], begins, days):
                await AccessData(data.database).tell(f"credits_{days}", user["email"], user["_id"])
                told += 1
    return {"told": told, "begun": begun, "credited": credited}


async def look_after_start(data: CreditData, settings: Settings, pause: float = PAUSE) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            done = await look(data, settings, datetime.now(UTC))
            if any(done.values()):
                logger.info("the day of credits", extra=done)
        except Exception:  # tried again an hour later
            logger.exception("could not look at the day of credits")
        await asyncio.sleep(pause)
