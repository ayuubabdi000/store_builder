"""Asks for the password once more, before something important."""

from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.auth.service import User, check_password, limit_attempts
from store_builder.core.database import AccountData
from store_builder.core.errors import AppError

MOST = 10  # in 15 minutes, right or wrong


class Password(Strict):
    password: str = Field(min_length=1, max_length=128)


async def confirm_password(accounts: AccountData, user: User, password: str) -> None:
    await limit_attempts(accounts, ("password", str(user.id), MOST))
    try:
        await check_password(accounts, user.email, password)
    except AppError:
        raise AppError(
            403,
            "wrong_password",
            "That is not your password.",
            "Type the password that you sign in with.",
        ) from None
