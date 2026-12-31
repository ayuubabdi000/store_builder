"""The signed-in person's own account."""

import logging
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import IO, Literal

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import Field
from starlette.background import BackgroundTask

from store_builder.accounts.deleting import DeletionView, change_mind, delete_account
from store_builder.accounts.export import make_file
from store_builder.accounts.password import Password, confirm_password
from store_builder.agents.schemas import Strict
from store_builder.auth import second
from store_builder.auth.routes import (
    Access,
    Accounts,
    CurrentUser,
    Email,
    NewPassword,
    need_mail,
    session_key,
)
from store_builder.auth.service import User, attempt_key, hash_password, limit_attempts
from store_builder.core.config import Settings
from store_builder.core.database import (
    AccountData,
    Language,
    LeavingData,
    SilentData,
    TrustData,
)
from store_builder.core.errors import AppError, not_found
from store_builder.mail.messages import mail_works, tell
from store_builder.trust.terms import check
from store_builder.usage.limits import use_of
from store_builder.workspaces.access import allowance

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/account", tags=["account"])
MOST_DOWNLOADS = 3  # a day
PIECE = 64 * 1024


class Use(Strict):
    used: int
    limit: int
    resets_at: datetime | None  # when it begins again


class AccountView(Strict):
    email: str
    confirmed: bool
    silent: bool  # our emails do not reach this address
    language: Language
    created_at: datetime
    delete_at: datetime | None
    mail: bool  # Store Builder can send messages
    use: dict[str, Use]  # empty if nothing is limited


class ChangeAccount(Strict):
    language: Language


class Agree(Strict):
    version: str = Field(max_length=40)
    adult: Literal[True]


class ChangePassword(Password):
    new: NewPassword


class ChangeEmail(Password):
    email: Email
    code: second.Code | None = None  # needed with a second step


def _leaving(request: Request) -> LeavingData:
    leaving: LeavingData = request.app.state.leaving
    return leaving


@router.get("")
async def read(user: CurrentUser, accounts: Accounts, request: Request) -> AccountView:
    return await _view(user, accounts, request)


def _silent(request: Request) -> SilentData:
    found: SilentData = request.app.state.silent
    return found


@router.post("/address-works", status_code=204)
async def address_works(user: CurrentUser, accounts: Accounts, request: Request) -> None:
    """Emails are sent to it again. If they come back once more, it is marked again."""
    await limit_attempts(accounts, ("address-works", str(user.id), 2))
    if await _silent(request).works_again(user.email, user.id, datetime.now(UTC)):
        logger.info("an address works again", extra={"user_id": user.id})


async def _view(user: User, accounts: AccountData, request: Request) -> AccountView:
    record = await accounts.about_user(user.id)
    if record is None:
        raise not_found()
    share = await allowance(request, user)
    return AccountView(
        email=record["email"],
        confirmed="confirmed_at" in record,
        silent=await _silent(request).about(record["email"]) is not None,
        language=record.get("language", "en"),
        mail=mail_works(request),
        use={
            name: Use(**one) for name, one in (await use_of(request.app.state.usage, share)).items()
        },
        created_at=record["created_at"],
        delete_at=await _leaving(request).waiting(user.id),
    )


@router.patch("")
async def change(
    body: ChangeAccount, user: CurrentUser, accounts: Accounts, access: Access, request: Request
) -> AccountView:
    await access.set_language(user.id, body.language)
    return await _view(user, accounts, request)


class OpenedView(Strict):
    at: datetime
    store: str
    reason: str


@router.get("/accesses")
async def accesses(user: CurrentUser, access: Access) -> list[OpenedView]:
    """When the people who run Store Builder opened something private, and why."""
    return [OpenedView(**one) for one in await access.accesses(user.id)]


@router.post("/terms", status_code=204)
async def agree(body: Agree, user: CurrentUser, request: Request) -> None:
    settings: Settings = request.app.state.settings
    if version := check(settings, body.version, body.adult):
        trust: TrustData = request.app.state.trust
        await trust.agree(user.id, version)
        logger.info("terms agreed", extra={"user_id": user.id, "version": version})


@router.post("/password", status_code=204)
async def change_password(
    body: ChangePassword, user: CurrentUser, accounts: Accounts, access: Access, request: Request
) -> None:
    """Every other device is signed out, and this one stays."""
    await confirm_password(accounts, user, body.password)
    await access.set_password(user.id, await hash_password(body.new), session_key(request))
    await tell(request, "password_changed", user.email, user.id)
    logger.info("password changed", extra={"user_id": user.id})


@router.post("/email", status_code=202)
async def change_email(
    body: ChangeEmail, user: CurrentUser, accounts: Accounts, request: Request
) -> None:
    """The new address counts once its link was opened. Never says that somebody else has it."""
    need_mail(request)
    await confirm_password(accounts, user, body.password)
    await second.confirm_code(accounts, request.app.state.settings, user.id, body.code)
    await limit_attempts(accounts, ("new-email", str(user.id), 5))
    await tell(request, "new_email", body.email, user.id)


@router.post("/deletion")
async def ask(
    body: Password, user: CurrentUser, accounts: Accounts, request: Request
) -> DeletionView:
    await confirm_password(accounts, user, body.password)
    due = await delete_account(_leaving(request), user.id)
    await tell(request, "deletion_started", user.email, user.id)
    return DeletionView(delete_at=due)


@router.delete("/deletion")
async def keep(user: CurrentUser, request: Request) -> DeletionView:
    leaving = _leaving(request)
    if await leaving.waiting(user.id):
        await change_mind(leaving, user.id)
        await tell(request, "deletion_withdrawn", user.email, user.id)
        logger.info("deletion withdrawn", extra={"user_id": user.id})
    return DeletionView(delete_at=None)


@router.post("/download")
async def download(
    body: Password, user: CurrentUser, accounts: Accounts, request: Request
) -> StreamingResponse:
    """One file with everything that belongs to this person. A person can open it without us."""
    await confirm_password(accounts, user, body.password)
    today = datetime.now(UTC)
    key = attempt_key("download", str(user.id), today.date().isoformat())
    if await accounts.count_attempt(key, today + timedelta(days=1)) > MOST_DOWNLOADS:
        raise AppError(
            429,
            "too_many_downloads",
            f"You can download your data {MOST_DOWNLOADS} times a day.",
            "Try again tomorrow.",
        )
    record = await accounts.about_user(user.id)
    if record is None:
        raise not_found()
    workspaces = await accounts.list_workspaces(user.id)
    state = request.app.state
    for name, found in (
        ("plan_payments", await state.plans.payments(user.id)),
        ("checkouts", await state.checkouts.of(user.id)),
        ("credit_payments", await state.purchases.payments(user.id)),
        ("credit_checkouts", await state.credit_checkouts.of(user.id)),
    ):
        record[name] = [
            {key: value for key, value in one.items() if key not in ("account_id", "plan_id")}
            for one in found
        ]
    record["credits"] = await state.credits.everything(user.id, today)
    file = await make_file(record, workspaces, accounts.open_store)
    logger.info("data downloaded", extra={"user_id": user.id})
    return StreamingResponse(
        _pieces(file),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="store-builder-data.zip"'},
        background=BackgroundTask(file.close),
    )


def _pieces(file: IO[bytes]) -> Iterator[bytes]:
    while piece := file.read(PIECE):
        yield piece
