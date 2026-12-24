"""Account routes, and the sign-in check that other routes depend on."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from store_builder.auth import service
from store_builder.auth.service import User
from store_builder.core.config import Settings
from store_builder.core.database import AccountData
from store_builder.core.errors import AppError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["accounts"])

Email = Annotated[EmailStr, Field(max_length=254), AfterValidator(str.lower)]


class NewAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=12, max_length=128)


class SignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)


def get_accounts(request: Request) -> AccountData:
    accounts: AccountData = request.app.state.accounts
    return accounts


Accounts = Annotated[AccountData, Depends(get_accounts)]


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
    user = await service.find_user(accounts, token) if token else None
    if user is None:
        raise AppError(401, "signed_out", "You are signed out.", "Sign in to continue.")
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


def _address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", status_code=201)
async def register(
    body: NewAccount, request: Request, response: Response, accounts: Accounts
) -> User:
    await service.limit_attempts(accounts, ("register", _address(request), 20))
    settings: Settings = request.app.state.settings
    if not settings.may_join(body.email):
        raise AppError(
            403,
            "sign_up_closed",
            "New accounts are closed here.",
            "Ask the owner of this Store Builder to add your email.",
        )
    user = await service.register(accounts, body.email, body.password)
    await _begin(request, response, accounts, user)
    logger.info("account created", extra={"user_id": user.id})
    return user


@router.post("/sign-in")
async def sign_in(body: SignIn, request: Request, response: Response, accounts: Accounts) -> User:
    address = _address(request)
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


@router.get("/me")
async def me(user: CurrentUser) -> User:
    return user
