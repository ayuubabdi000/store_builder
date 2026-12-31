"""Account routes, and the sign-in check that other routes depend on."""

import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from store_builder.accounts.links import link_over
from store_builder.auth import second, service
from store_builder.auth.service import User
from store_builder.core.config import Settings
from store_builder.core.database import (
    AccessData,
    AccountData,
    DuplicateRecord,
    Language,
    LinkKind,
    SignUpData,
)
from store_builder.core.errors import AppError
from store_builder.mail.messages import mail_works, tell
from store_builder.trust.terms import check, terms_needed

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["accounts"])

Email = Annotated[EmailStr, Field(max_length=254), AfterValidator(str.lower)]

FREE = re.compile(r"/api/v1/(?:auth|account)(?:/|$)")  # what nobody has to agree for
MOST_IN_AN_HOUR = 200  # sign-ups of everybody together. Then sign-up closes itself.
MOST_MESSAGES = 5  # a day, for one address that signs up again and again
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
    open: bool  # everybody may join, and finishes with a link from a message
    terms: str | None  # the version that is in force


class SignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)


class Ticket(BaseModel):
    ticket: str  # the password was right, and a code is missing


class SecondCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket: str = Field(max_length=200)
    code: second.Code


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


async def begin_session(
    request: Request, response: Response, accounts: AccountData, user: User
) -> None:
    old = _token(request)
    if old:
        await service.end_session(accounts, old)
    settings: Settings = request.app.state.settings
    response.set_cookie(
        cookie_name(settings),
        await service.start_session(accounts, user, request.headers.get("user-agent", "")),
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
) -> User | None:
    """With open sign-up the answer is always the same, and empty. A message has the rest."""
    # Many people share one address on mobile networks (FR-337).
    await service.limit_attempts(accounts, ("register", visitor(request), 60))
    settings: Settings = request.app.state.settings
    terms = check(settings, body.terms, body.adult)
    if body.invite:
        user = await _register_invited(access, body, terms)
    elif await sign_up_open(request):
        await _join(request, accounts, body, terms)
        response.status_code = 202
        return None
    elif settings.may_join(body.email):
        user = await service.register(accounts, body.email, body.password, body.language, terms)
    else:
        raise service.closed()
    await tell(request, "confirm", user.email, user.id)
    await begin_session(request, response, accounts, user)
    logger.info("account created", extra={"user_id": user.id})
    return user


@router.post("/sign-in")
async def sign_in(
    body: SignIn, request: Request, response: Response, accounts: Accounts
) -> User | Ticket:
    """With a second step, the right password alone gives no session (FR-507)."""
    address = visitor(request)
    await service.limit_attempts(
        accounts,
        ("sign-in", f"{address}\n{body.email}", 10),
        ("sign-in-address", address, 50),
        ("sign-in-email", body.email, 100),
    )
    user = await service.check_password(accounts, body.email, body.password)
    if second.is_on(await accounts.about_user(user.id)):
        response.status_code = 202
        return Ticket(ticket=second.make_ticket(request.app.state.settings, user.id))
    await begin_session(request, response, accounts, user)
    logger.info("signed in", extra={"user_id": user.id})
    return user


@router.post("/second")
async def second_step(
    body: SecondCode, request: Request, response: Response, accounts: Accounts
) -> User:
    await service.limit_attempts(accounts, ("second-address", visitor(request), 50))
    settings: Settings = request.app.state.settings
    user_id = second.read_ticket(settings, body.ticket)
    record = await accounts.about_user(user_id) if user_id else None
    if record is None or not second.is_on(record):
        raise AppError(401, "sign_in_again", "That took too long.", "Sign in again.")
    if not await second.code_fits(accounts, settings, record, body.code):
        raise second.wrong_code(401)
    user = User(id=record["_id"], email=record["email"])
    await begin_session(request, response, accounts, user)
    logger.info("signed in with a second step", extra={"user_id": user.id})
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


async def sign_up_open(request: Request) -> bool:
    if not mail_works(request):
        return False
    sign_up: SignUpData = request.app.state.sign_up
    return bool((await sign_up.state())["sign_up"] == "open")


async def _join(
    request: Request, accounts: AccountData, body: NewAccount, terms: str | None
) -> None:
    """Does the same work for a new and a known address, so that nobody can tell them apart."""
    now = datetime.now(UTC)
    key = service.attempt_key("join", body.email, now.date().isoformat())
    if await accounts.count_attempt(key, now + timedelta(days=1)) > MOST_MESSAGES:
        return  # nobody can fill somebody else's mailbox
    sign_up: SignUpData = request.app.state.sign_up
    if await sign_up.recent(now - timedelta(hours=1)) >= MOST_IN_AN_HOUR:
        if await sign_up.close_itself():
            logger.warning("sign-up closed itself")
        raise service.closed()
    record = await service.new_user(body.email, body.password, body.language, terms)
    user_id = await sign_up.add(record)
    await tell(request, "join" if user_id else "known", body.email, user_id)
    logger.info("signed up")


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
    is_open = await sign_up_open(request)
    return Options(
        mail=mail_works(request),
        by_invitation=not is_open and bool(settings.allowed_emails.strip()),
        open=is_open,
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
    workspace_id: UUID | None = None  # of the store that it would delete. Only a number.


async def _look(body: LinkKey, request: Request, accounts: Accounts, access: Access) -> LinkSeen:
    await service.limit_attempts(accounts, ("link", visitor(request), 200))
    found = await access.find_link(service.hash_token(body.key), datetime.now(UTC))
    if found is None:
        raise link_over()
    store = found.get("on_store")
    space = await access.workspace_of(store) if store else None
    if store and space is None:
        raise link_over()  # the store is gone already
    return LinkSeen(kind=found["kind"], email=found["email"], workspace_id=space)


@router.post("/links/look", response_model_exclude_none=True)
async def look(body: LinkKey, request: Request, accounts: Accounts, access: Access) -> LinkSeen:
    """What a link is for. It can still be used afterwards."""
    return await _look(body, request, accounts, access)


@router.post("/links", response_model_exclude_none=True)
async def use(
    body: UseLink, request: Request, response: Response, accounts: Accounts, access: Access
) -> LinkSeen:
    """Works without signing in, because a message is often opened on another device."""
    seen = await _look(body, request, accounts, access)
    if seen.kind == "delete_store":  # only its owner, signed in, with the last button (FR-1212)
        raise AppError(
            409,
            "sign_in_first",
            "This link needs its owner.",
            "Sign in, open the link again, and press the last button.",
            work_saved=True,
        )
    password_hash = None
    if seen.kind in ("password", "join"):
        if body.password is None:
            raise AppError(
                422,
                "invalid_input",
                "Some details need fixing.",
                "Type a password.",
                fields={"password": "Use between 12 and 128 characters."},
            )
        if seen.kind == "password":
            password_hash = await service.hash_password(body.password)
        else:
            password_hash = await _chosen_password(accounts, seen.email, body.password)
    used = await access.use_link(service.hash_token(body.key), datetime.now(UTC), password_hash)
    if used is None:
        raise link_over()
    logger.info("link used", extra={"user_id": used["user_id"], "kind": seen.kind})
    if seen.kind == "password":
        await tell(request, "password_changed", used["old_email"], used["user_id"])
    elif seen.kind == "new_email":
        await tell(request, "email_changed", used["old_email"], used["user_id"])
    elif seen.kind == "join":
        await begin_session(request, response, accounts, User(id=used["user_id"], email=seen.email))
    return seen


async def _chosen_password(accounts: AccountData, email: str, password: str) -> str:
    """Somebody else may have signed up with this address, and hopes that its owner confirms it."""
    await service.limit_attempts(accounts, ("join", email, 10))
    record = await accounts.find_user_by_email(email)
    if not await service.password_fits(record, password) or record is None:
        raise AppError(
            403,
            "wrong_password",
            "That is not the password that was chosen.",
            "Try again, or ask for a new password.",
        )
    return str(record["password_hash"])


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
