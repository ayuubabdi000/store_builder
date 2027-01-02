"""How emails do, for the operator. No text, and no address but those of accounts that asked."""

from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.core.config import Settings
from store_builder.core.database import AccessData, MailData, NewsData, SilentData, TrustData
from store_builder.core.errors import AppError

router = APIRouter()


@router.get("/mail")
async def read(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    mail: MailData = request.app.state.mail
    silent: SilentData = request.app.state.silent
    news: NewsData = request.app.state.news
    now = datetime.now(UTC)
    state, (day, month) = await mail.state(), await mail.used(now)
    per_day, per_month = settings.mail_limits
    waits = state.get("wait_until")
    return {
        "service": settings.mail_provider,
        "reports": bool(settings.mail_reports_password.get_secret_value()),
        "day": {"used": day, "limit": per_day},
        "month": {"used": month, "limit": per_month},
        "waiting": await mail.waiting(),
        "wrong_since": state.get("wrong_since"),
        "waits_until": waits if waits and waits > now else None,
        "kinds": await mail.numbers(now),
        "still_blocked": await silent.still_blocked(),
        "newsletters": settings.newsletters,
        "news_stores": await news.stores(),
    }


class Decision(Strict):
    address: str = Field(min_length=1, max_length=200)  # of the store, or its first part
    decision: Literal["allowed", "stopped"]


@router.post("/newsletters", status_code=204)
async def decide(body: Decision, request: Request) -> None:
    """Whether one store may write to its readers. Without NEWSLETTERS=on, none can."""
    trust: TrustData = request.app.state.trust
    news: NewsData = request.app.state.news
    access: AccessData = request.app.state.access
    plain = body.address.strip().lower().removeprefix("https://").partition(".")[0]
    store_id = await trust.store_named(plain)
    if store_id is None:
        raise AppError(
            404, "not_found", "There is no store with this address.", "Look at its address again."
        )
    await news.set_state(store_id, body.decision)
    await access.note(f"news_{body.decision}", on_store=store_id)
