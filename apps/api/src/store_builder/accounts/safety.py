"""The second step, and where somebody is signed in (006, FR-507, FR-508)."""

import logging
import secrets
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Request

from store_builder.accounts.password import Password, confirm_password
from store_builder.agents.schemas import Strict
from store_builder.auth import second
from store_builder.auth.routes import Accounts, CurrentUser, session_key
from store_builder.auth.service import limit_attempts
from store_builder.core.config import Settings
from store_builder.core.errors import AppError, not_found
from store_builder.mail.messages import tell
from store_builder.operator.proof import step_of

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/account", tags=["account"])


class SecondStepView(Strict):
    offered: bool
    on_since: datetime | None
    spare_left: int


class Connect(Strict):
    key: str  # to type into the app
    link: str  # opens the app on this phone


class CodeOnly(Strict):
    code: second.Code


class PasswordAndCode(Password):
    code: second.Code


class SpareCodes(Strict):
    codes: list[str]  # shown once


class SessionView(Strict):
    id: UUID
    about: str | None
    created_at: datetime
    seen_on: datetime | None
    here: bool


def _settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


@router.get("/second-step")
async def read(user: CurrentUser, accounts: Accounts, request: Request) -> SecondStepView:
    record = await accounts.about_user(user.id) or {}
    step = record.get("second_step") or {}
    on = second.is_on(record)
    return SecondStepView(
        offered=second.offered(_settings(request)),
        on_since=step["on_since"] if on else None,
        spare_left=len(step["spare"]) if on else 0,
    )


@router.post("/second-step")
async def begin(body: Password, user: CurrentUser, accounts: Accounts, request: Request) -> Connect:
    """Nothing is on yet. Beginning again ends an earlier try."""
    settings = _settings(request)
    if not second.offered(settings):
        raise AppError(
            409,
            "not_offered",
            "This is not possible yet.",
            "Ask the person who runs Store Builder.",
            work_saved=True,
        )
    await confirm_password(accounts, user, body.password)
    number = secrets.token_bytes(16)
    if not await accounts.begin_second_step(user.id, number):
        raise AppError(409, "already_on", "Your second step is on already.", "Load the page again.")
    key = second.app_secret(settings, user.id, number)
    return Connect(key=key, link=second.app_link(key, user.email))


@router.post("/second-step/confirm")
async def confirm(
    body: CodeOnly, user: CurrentUser, accounts: Accounts, request: Request
) -> SpareCodes:
    """The first right code switches it on, and signs out all other devices."""
    settings = _settings(request)
    await limit_attempts(accounts, ("second", str(user.id), second.MOST))
    record = await accounts.about_user(user.id) or {}
    pending = record.get("second_step")
    if not pending or second.is_on(record):
        raise AppError(409, "begin_again", "Please begin again.", "Load the page again.")
    key = second.app_secret(settings, user.id, pending["number"])
    step = step_of(key, "".join(body.code.split())) if second.offered(settings) else None
    if step is None:
        raise second.wrong_code()
    codes = second.new_spare_codes()
    prints = [second.fingerprint(settings, user.id, one) for one in codes]
    if not await accounts.finish_second_step(
        user.id, pending["number"], step, prints, session_key(request)
    ):
        raise AppError(409, "begin_again", "Please begin again.", "Load the page again.")
    await tell(request, "second_on", user.email, user.id)
    logger.info("second step on", extra={"user_id": user.id})
    return SpareCodes(codes=codes)


@router.post("/second-step/spare")
async def spare(
    body: PasswordAndCode, user: CurrentUser, accounts: Accounts, request: Request
) -> SpareCodes:
    """New ones. The old ones end."""
    await _both(body, user, accounts, request)
    codes = second.new_spare_codes()
    prints = [second.fingerprint(_settings(request), user.id, one) for one in codes]
    await accounts.set_spare(user.id, prints)
    await tell(request, "second_spare", user.email, user.id)
    return SpareCodes(codes=codes)


@router.delete("/second-step", status_code=204)
async def switch_off(
    body: PasswordAndCode, user: CurrentUser, accounts: Accounts, request: Request
) -> None:
    await _both(body, user, accounts, request)
    await accounts.end_second_step(user.id)
    await tell(request, "second_off", user.email, user.id)
    logger.info("second step off", extra={"user_id": user.id})


async def _both(
    body: PasswordAndCode, user: CurrentUser, accounts: Accounts, request: Request
) -> None:
    if not second.is_on(await accounts.about_user(user.id)):
        raise AppError(409, "not_on", "Your second step is not on.", "Load the page again.")
    await confirm_password(accounts, user, body.password)
    await second.confirm_code(accounts, _settings(request), user.id, body.code)


@router.get("/sessions")
async def sessions(user: CurrentUser, accounts: Accounts, request: Request) -> list[SessionView]:
    """Where this person is signed in, the newest first."""
    here = session_key(request)
    return [
        SessionView(
            id=one["_id"],
            about=one.get("about"),
            created_at=one["created_at"],
            seen_on=one.get("seen_on"),
            here=one["token_hash"] == here,
        )
        for one in await accounts.sessions_of(user.id, datetime.now(UTC))
    ]


@router.delete("/sessions/{session_id}", status_code=204)
async def end(session_id: UUID, user: CurrentUser, accounts: Accounts) -> None:
    if not await accounts.end_one_session(user.id, session_id):
        raise not_found()
    logger.info("one device signed out", extra={"user_id": user.id})
