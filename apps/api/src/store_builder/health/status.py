"""What is wrong on this server, in one answer (contracts/public-pages.md).

In words, for the operator, in the terminal of the API:
python -m store_builder.health.status
"""

import asyncio
import hmac
import logging
import shutil
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from store_builder.accounts.plans import NOTES, state_of
from store_builder.auth.routes import CurrentUser
from store_builder.core.config import Settings, get_settings
from store_builder.core.database import (
    Client,
    CreditData,
    LookData,
    MailData,
    OrderData,
    PlanData,
    ServerData,
    SignData,
    SignUpData,
    SilentData,
    connect,
    is_ready,
)
from store_builder.credits.routes import next_prices
from store_builder.usage.limits import COUNTED, NEAR, use_of
from store_builder.workspaces.access import allowance

logger = logging.getLogger(__name__)
router = APIRouter()
owner_router = APIRouter(prefix="/notes", tags=["notes"])
ALIVE = timedelta(minutes=2)
BACKUP = timedelta(hours=26)
LEAST_SPACE = 0.15
KEPT = 5.0  # seconds that one look is used for everybody who asks
SLOW = 8.0  # seconds
# What matters for an owner's work.
FOR_OWNERS = ("worker", "text", "pictures", "search", "mail")
# part: (what it means, what to do first)
PARTS = {
    "database": (
        "The database does not answer. Nothing works without it.",
        "In Dokploy, look whether store-builder-mongo runs, and at its log. Start it again.",
    ),
    "worker": (
        "The worker has stopped. New work waits, and nothing is lost.",
        "In Dokploy, look at the log of store-builder-worker, and start it again.",
    ),
    "shops": (
        "The program that shows published stores has stopped. Shoppers see no store.",
        "In Dokploy, look at the log of store-builder-shops, and start it again.",
    ),
    "stores": (
        "At least one published store has not opened for 5 minutes.",
        "In Dokploy, look whether store-builder-runner runs, and at the log of "
        "store-builder-shops.",
    ),
    "previews": (
        "The program for private previews has stopped. New addresses get no certificate either.",
        "In Dokploy, look at the log of store-builder-previews, and start it again.",
    ),
    "backup": (
        "There was no good backup for 26 hours.",
        "In the terminal of store-builder-backup, run: backup.sh now",
    ),
    "space": (
        "Less than 15 of 100 parts of the disk are free.",
        "In Dokploy, remove unused Docker images. Never remove volumes.",
    ),
    "text": (
        "The AI service for texts keeps failing.",
        "Look at the service's own page: is it down, or is your amount used up?",
    ),
    "pictures": (
        "The picture service keeps failing.",
        "At Cloudflare the free amount may be used up. It comes back at midnight UTC.",
    ),
    "search": (
        "The product search keeps failing.",
        "Look at your account at the search service: are there credits left?",
    ),
    "mail": (
        "Emails cannot be sent.",
        "Look at your account at the email service, and at MAIL_ in the settings.",
    ),
    "mail_setting": (
        "The email service refuses our key or our address. No email goes out, and all wait.",
        "At the service, look whether the key is still valid and the domain is proven. Then look "
        "at LETTR_KEY and MAIL_FROM. Emails are given up after 3 days.",
    ),
    "mail_amount": (
        "Most of the emails that your plan allows are used. The rest is kept for signing in and "
        "safety. All other emails wait for the next day, or the next month.",
        "In your overview, look at Emails. If it happens often, choose a bigger plan at the "
        "service, and then change MAIL_PER_DAY and MAIL_PER_MONTH.",
    ),
    "mail_silent": (
        "More than 5 of 100 emails came back today. If this goes on, others stop taking our "
        "emails.",
        "At the email service, look at the events: which addresses, and why.",
    ),
    "hosting": (
        "The hosting provider does not answer or refuses us. Your servers go on, but none can be "
        "bought or renewed.",
        "Look at your account there: is the key still valid? If all is well, wait an hour.",
    ),
    "payments": (
        "The payment service refuses us, so owners can only pay you by hand.",
        "Look at your account there: is a bill late, a wallet missing, or the key ended?",
    ),
    "servers": (
        "One of your servers has not answered for 5 minutes. After 15, its stores move to free "
        "places on other servers. Those without a place are closed until then.",
        "On the page Servers, look which one it is. Then look at it with your hosting provider.",
    ),
    "orders": (
        "It is not clear whether a server was bought or renewed. Nothing is ordered again by "
        "itself.",
        "Look in your account at the hosting provider. Then say on the page "
        "Servers what you found.",
    ),
    "renewals": (
        "A server ends within 10 days and cannot be renewed.",
        "On the page Servers, look what is missing: money, a limit, or your yes. You can also "
        "renew it at the hosting provider yourself.",
    ),
    "credits": (
        "The credits of at least one owner do not add up. Nothing was corrected.",
        "Do not give or remove credits now. Ask whoever builds Store Builder to look at it.",
    ),
    "sign_up": (
        "More than 200 people signed up within an hour, so sign-up closed itself.",
        "In your overview, look at the new accounts. Then open or close sign-up in Settings.",
    ),
}


async def look(settings: Settings, client: Client, now: datetime) -> list[str]:
    """The names of all parts that need somebody."""
    found = []
    try:
        async with asyncio.timeout(SLOW):
            if not await is_ready(client):
                raise ConnectionError
            signs = await SignData(client[settings.mongodb_database]).read()
            sign_up = await SignUpData(client[settings.mongodb_database]).state()
            gone = await ServerData(client[settings.mongodb_database]).any_gone()
            unclear = await OrderData(client[settings.mongodb_database]).any_unclear()
            mails = MailData(client[settings.mongodb_database])
            mail, bounce = await mails.state(), await mails.many_bounce(now)
    except Exception:
        logger.exception("the database does not answer")
        return ["database"]
    fresh = {name: trouble for name, at, trouble in signs if now - at < ALIVE}
    programs = ["worker", "previews"]
    if settings.deployment_provider == "server":
        programs.insert(1, "shops")
    found += [name for name in programs if name not in fresh]
    found += [one for name in programs for one in fresh.get(name, []) if one in PARTS]
    # Left by whoever asked last, and only taken away when it works again.
    refused = any(name == "payments" and trouble for name, _, trouble in signs)
    if refused and settings.payment_provider != "off":
        found.append("payments")
    if gone and settings.deployment_provider == "server":
        found.append("servers")
    if unclear:  # also after buying was switched off, because money may be gone
        found.append("orders")
    late = any(name == "renewals" and trouble for name, _, trouble in signs)
    if late and settings.hosting_provider != "off":
        found.append("renewals")
    if any(name == "credits" and trouble for name, _, trouble in signs):
        found.append("credits")
    if "wrong_since" in mail and settings.mail_provider != "off":
        found.append("mail_setting")
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if settings.mail_provider == "lettr":
        if today == mail.get("warned_day") or today.replace(day=1) == mail.get("warned_month"):
            found.append("mail_amount")
        if bounce:
            found.append("mail_silent")
    if sign_up["closed_itself"]:
        found.append("sign_up")
    if settings.backup_sign and not _backed_up(Path(settings.backup_sign), now):
        found.append("backup")
    space = shutil.disk_usage("/")
    if space.free < space.total * LEAST_SPACE:
        found.append("space")
    return found


def _backed_up(sign: Path, now: datetime) -> bool:
    try:
        return now - datetime.fromtimestamp(sign.stat().st_mtime, UTC) < BACKUP
    except OSError:
        return False


@router.get("/status")
async def read(request: Request) -> JSONResponse:
    settings: Settings = request.app.state.settings
    at, parts = getattr(request.app.state, "last_look", (0.0, []))
    if not at or time.monotonic() - at >= KEPT:
        parts = await look(settings, request.app.state.mongo, datetime.now(UTC))
        request.app.state.last_look = (time.monotonic(), parts)
    body: dict[str, object] = {"status": "trouble" if parts else "ok"}
    key = settings.watch_key.get_secret_value()
    given = request.headers.get("x-watch-key", "")
    if key and hmac.compare_digest(given.encode(errors="replace"), key.encode()):
        body["parts"] = parts
    return JSONResponse(body, 503 if parts else 200, {"Cache-Control": "no-store"})


@owner_router.get("")
async def notes(user: CurrentUser, request: Request) -> dict[str, object]:
    """What an owner should know while working. The page has the words for it."""
    settings: Settings = request.app.state.settings
    signs = await SignData(request.app.state.mongo[settings.mongodb_database]).read()
    worker = next((one for one in signs if one[0] == "worker"), None)
    if worker is None or datetime.now(UTC) - worker[1] >= ALIVE:
        trouble = ["worker"]
    else:
        trouble = [name for name in worker[2] if name in FOR_OWNERS]
    share = await allowance(request, user)
    use = await use_of(request.app.state.usage, share)
    near = [
        {"what": name, "used": one["used"], "limit": one["limit"]}
        for name, one in use.items()
        if name in COUNTED and one["limit"] and one["used"] >= one["limit"] * NEAR
    ]
    plan = await PlanData(request.app.state.mongo[settings.mongodb_database]).of(user.id)
    now = datetime.now(UTC)
    ends = plan and plan["paid_until"] <= now + timedelta(days=max(NOTES))
    # A free plan of a few days does not begin with a note.
    shown = plan and ends and (state_of(plan, now) != "runs" or plan["warned"])
    note = {"state": state_of(plan, now), "until": plan["paid_until"]} if plan and shown else None
    credits = CreditData(request.app.state.mongo[settings.mongodb_database])
    left = await credits.low(user.id, now) if share and share.prices is not None else None
    few = None if left is None else {"left": left}
    told = await next_prices(credits, now) if share and share.prices is not None else None
    dearer = {"begins": told.begins} if told else None
    begins = await credits.begins() if share else None
    coming = {"begins": begins} if begins and begins > now else None
    suppliers = await LookData(request.app.state.mongo[settings.mongodb_database]).open_changes(
        user.id
    )
    silent = SilentData(request.app.state.mongo[settings.mongodb_database])
    return {
        "trouble": trouble,
        "address_silent": await silent.about(user.email) is not None,
        "near": near,
        "plan": note,
        "credits": few,
        "dearer": dearer,
        "credits_from": coming,
        "suppliers": suppliers,
    }


def in_words(parts: list[str]) -> str:
    if not parts:
        return "Everything runs."
    return "\n\n".join(f"{PARTS[name][0]}\n  First: {PARTS[name][1]}" for name in parts)


async def main() -> str:
    settings = get_settings()
    client = connect(settings.mongodb_uri.get_secret_value())
    try:
        return in_words(await look(settings, client, datetime.now(UTC)))
    finally:
        await client.close()


if __name__ == "__main__":
    print(asyncio.run(main()))
