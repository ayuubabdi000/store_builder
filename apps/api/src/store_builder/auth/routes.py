"""Account routes, and the sign-in check that other routes depend on."""

import logging
import re
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from store_builder.accounts.links import link_over
from store_builder.auth import service
from store_builder.auth.service import User
from store_builder.core.config import Settings
from store_builder.core.database import (
    AccessData,
    AccountData,
    DuplicateRecord,
    Language,
    LinkKind,
)
from store_builder.core.errors import AppError
from store_builder.mail.messages import mail_works, tell
from store_builder.trust.terms import check, terms_needed

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["accounts"])

Email = Annotated[EmailStr, Field(max_length=254), AfterValidator(str.lower)]

FREE = re.compile(r"/api/v1/(?:auth|account)(?:/|$)")  # what nobody has to agree for
NewPassword = Annotated[str, Field(min_length=12, max_length=128)]


class NewAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: NewPassword
    invite: str | None = Field(None, max_length=200)
    language: Language = "en"
    terms: str | None = Field(None, max_length=40)
    adult: bool = False


class Forgot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class Options(BaseModel):
    mail: bool  # Store Builder can send messages
    by_invitation: bool
    terms: str | None  # the version that is in force


class SignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)


def get_accounts(request: Request) -> AccountData:
    accounts: AccountData = request.app.state.accounts
    return accounts


Accounts = Annotated[AccountData, Depends(get_accounts)]


def get_access(request: Request) -> AccessData:
    access: AccessData = request.app.state.access
    return access


Access = Annotated[AccessData, Depends(get_access)]


def cookie_name(settings: Settings) -> str:
    # Browsers accept a __Host- cookie only over HTTPS and only from the exact same site.
    return "__Host-sb_session" if settings.app_env == "production" else "sb_session"


def _token(request: Request) -> str | None:
    return request.cookies.get(cookie_name(request.app.state.settings))


def session_key(request: Request) -> bytes:
    """Names the current session without revealing its token."""
    return service.hash_token(_token(request) or "")


async def signed_in_user(request: Request, accounts: Accounts) -> User:
    token = _token(request)
    settings: Settings = request.app.state.settings
    user = await service.find_user(accounts, token, settings.terms_version) if token else None
    if user is None:
        raise AppError(401, "signed_out", "You are signed out.", "Sign in to continue.")
    # Without agreeing, a person can still look at everything, take it along, and leave.
    if request.method != "GET" and not FREE.match(request.url.path):
        if user.blocked:
            raise AppError(
                403,
                "blocked",
                f"Your account is blocked. The reason: {user.blocked}",
                "You can write to us, download your data, or delete your account.",
                work_saved=True,
            )
        if user.terms_needed:
            raise terms_needed()
    return user


CurrentUser = Annotated[User, Depends(signed_in_user)]


async def _begin(request: Request, response: Response, accounts: AccountData, user: User) -> None:
    old = _token(request)
    if old:
        await service.end_session(accounts, old)
    settings: Settings = request.app.state.settings
    response.set_cookie(
        cookie_name(settings),
        await service.start_session(accounts, user),
        max_age=int(service.SESSION_LENGTH.total_seconds()),
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )


def visitor(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", status_code=201)
async def register(
    body: NewAccount,
    request: Request,
    response: Response,
    accounts: Accounts,
    access: Access,
) -> User:
    await service.limit_attempts(accounts, ("register", visitor(request), 20))
    settings: Settings = request.app.state.settings
    terms = check(settings, body.terms, body.adult)
    if body.invite:
        user = await _register_invited(access, body, terms)
    elif settings.may_join(body.email):
        user = await service.register(accounts, body.email, body.password, body.language, terms)
    else:
        raise service.closed()
    await tell(request, "confirm", user.email, user.id)
    await _begin(request, response, accounts, user)
    logger.info("account created", extra={"user_id": user.id})
    return user


@router.post("/sign-in")
async def sign_in(body: SignIn, request: Request, response: Response, accounts: Accounts) -> User:
    address = visitor(request)
    await service.limit_attempts(
        accounts,
        ("sign-in", f"{address}\n{body.email}", 10),
        ("sign-in-address", address, 50),
        ("sign-in-email", body.email, 100),
    )
    user = await service.check_password(accounts, body.email, body.password)
    await _begin(request, response, accounts, user)
    logger.info("signed in", extra={"user_id": user.id})
    return user


@router.post("/sign-out", status_code=204)
async def sign_out(request: Request, response: Response, accounts: Accounts) -> None:
    token = _token(request)
    if token:
        await service.end_session(accounts, token)
    settings: Settings = request.app.state.settings
    response.delete_cookie(
        cookie_name(settings),
        path="/",
        secure=settings.app_env == "production",
        httponly=True,
        samesite="lax",
    )


async def _register_invited(access: AccessData, body: NewAccount, terms: str | None) -> User:
    key = service.hash_token(body.invite or "")
    invitation = await access.find_link(key, datetime.now(UTC))
    if invitation is None or invitation["kind"] != "invite":
        raise link_over()
    if invitation["email"] != body.email:
        raise service.closed()
    record = await service.new_user(body.email, body.password, body.language, terms)
    try:
        if not await access.create_invited(record, key, datetime.now(UTC)):
            raise link_over()
    except DuplicateRecord:
        raise service.closed() from None
    return User(id=record["_id"], email=body.email)


@router.get("/options")
async def options(request: Request) -> Options:
    settings: Settings = request.app.state.settings
    return Options(
        mail=mail_works(request),
        by_invitation=bool(settings.allowed_emails.strip()),
        terms=settings.terms_version or None,
    )


@router.post("/forgot", status_code=202)
async def forgot(body: Forgot, request: Request, accounts: Accounts) -> None:
    """Never says whether the account exists. The worker finds out, a moment later."""
    await service.limit_attempts(accounts, ("forgot", visitor(request), 20))
    try:
        await service.limit_attempts(accounts, ("forgot-email", body.email, 3))
    except AppError:
        return  # nobody can fill somebody else's mailbox, and nobody learns that it was tried
    await tell(request, "password", body.email)


class LinkKey(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=200)


class UseLink(LinkKey):
    password: NewPassword | None = None


class LinkSeen(BaseModel):
    kind: LinkKind
    email: str


async def _look(body: LinkKey, request: Request, accounts: Accounts, access: Access) -> LinkSeen:
    await service.limit_attempts(accounts, ("link", visitor(request), 60))
    found = await access.find_link(service.hash_token(body.key), datetime.now(UTC))
    if found is None:
        raise link_over()
    return LinkSeen(kind=found["kind"], email=found["email"])


@router.post("/links/look")
async def look(body: LinkKey, request: Request, accounts: Accounts, access: Access) -> LinkSeen:
    """What a link is for. It can still be used afterwards."""
    return await _look(body, request, accounts, access)


@router.post("/links")
async def use(body: UseLink, request: Request, accounts: Accounts, access: Access) -> LinkSeen:
    """Works without signing in, because a message is often opened on another device."""
    seen = await _look(body, request, accounts, access)
    password_hash = None
    if seen.kind == "password":
        if body.password is None:
            raise AppError(
                422,
                "invalid_input",
                "Some details need fixing.",
                "Choose a new password.",
                fields={"password": "Use between 12 and 128 characters."},
            )
        password_hash = await service.hash_password(body.password)
    used = await access.use_link(service.hash_token(body.key), datetime.now(UTC), password_hash)
    if used is None:
        raise link_over()
    logger.info("link used", extra={"user_id": used["user_id"], "kind": seen.kind})
    if seen.kind == "password":
        await tell(request, "password_changed", used["old_email"], used["user_id"])
    elif seen.kind == "new_email":
        await tell(request, "email_changed", used["old_email"], used["user_id"])
    return seen


@router.post("/confirm", status_code=202)
async def confirm(user: CurrentUser, request: Request, accounts: Accounts) -> None:
    """Sends the confirming link again."""
    need_mail(request)
    await service.limit_attempts(accounts, ("confirm", str(user.id), 3))
    await tell(request, "confirm", user.email, user.id)


def need_mail(request: Request) -> None:
    if not mail_works(request):
        raise AppError(
            409,
            "mail_off",
            "Store Builder cannot send emails yet.",
            "Ask the person who runs Store Builder for a link.",
            work_saved=True,
        )


@router.post("/sign-out-everywhere", status_code=204)
async def sign_out_everywhere(user: CurrentUser, response: Response, access: Access) -> None:
    await access.end_sessions(user.id)
    logger.info("signed out everywhere", extra={"user_id": user.id})


@router.get("/me")
async def me(user: CurrentUser) -> User:
    return user
