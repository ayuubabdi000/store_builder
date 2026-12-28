"""A second step when signing in: a code from an app, or a spare code (006, FR-507).

The app's secret is calculated from ACCOUNT_SECRET and a random number of the account. So a stolen
copy of the database is not enough to make codes. Without the setting, nobody can switch it on, and
whoever has it on already stays protected: no code fits.
"""

import base64
import hashlib
import hmac
import secrets
import time
from typing import Annotated
from urllib.parse import quote, urlencode
from uuid import UUID

from pydantic import Field

from store_builder.auth.service import limit_attempts
from store_builder.core.config import Settings
from store_builder.core.database import AccountData, Record
from store_builder.core.errors import AppError
from store_builder.operator.proof import step_of

SPARE = 8
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # without those that look alike
TICKET_LASTS = 5 * 60  # seconds
MOST = 5  # codes in 15 minutes, right or wrong
Code = Annotated[str, Field(min_length=1, max_length=20)]


def _key(settings: Settings) -> bytes:
    return settings.account_secret.get_secret_value().encode()


def offered(settings: Settings) -> bool:
    return bool(_key(settings))


def is_on(user: Record | None) -> bool:
    return "on_since" in ((user or {}).get("second_step") or {})


def _seal(settings: Settings, what: str, *parts: bytes) -> bytes:
    return hmac.new(_key(settings), b"\n".join([what.encode(), *parts]), hashlib.sha256).digest()


def app_secret(settings: Settings, user_id: UUID, number: bytes) -> str:
    """16 letters, which somebody can also type."""
    return base64.b32encode(_seal(settings, "app", user_id.bytes, number)[:10]).decode()


def app_link(secret: str, email: str) -> str:
    """Opens the app on a phone."""
    more = urlencode({"secret": secret, "issuer": "Store Builder"}, quote_via=quote)
    return f"otpauth://totp/{quote(f'Store Builder:{email}')}?{more}"


def new_spare_codes() -> list[str]:
    def four() -> str:
        return "".join(secrets.choice(LETTERS) for _ in range(4))

    return [f"{four()}-{four()}" for _ in range(SPARE)]


def fingerprint(settings: Settings, user_id: UUID, spare: str) -> bytes:
    return _seal(settings, "spare", user_id.bytes, _plain(spare).encode())


def _plain(given: str) -> str:
    return "".join(given.split()).replace("-", "").lower()


def make_ticket(settings: Settings, user_id: UUID) -> str:
    """Says that the password was right. Without a code it opens nothing."""
    text = f"{user_id.hex}.{int(time.time()) + TICKET_LASTS}"
    return f"{text}.{_seal(settings, 'ticket', text.encode()).hex()}"


def read_ticket(settings: Settings, ticket: str) -> UUID | None:
    text, _, seal = ticket.rpartition(".")
    right = _seal(settings, "ticket", text.encode()).hex()
    if not offered(settings) or not hmac.compare_digest(seal.encode(), right.encode()):
        return None
    user_id, _, until = text.partition(".")
    return UUID(user_id) if int(until) >= time.time() else None


def wrong_code(status: int = 403) -> AppError:
    return AppError(
        status,
        "wrong_code",
        "That code is not right, or was used already.",
        "Wait for the next one in your app, or use a spare code.",
    )


async def code_fits(accounts: AccountData, settings: Settings, user: Record, given: str) -> bool:
    """A code from the app, or a spare one. Each of them works once."""
    await limit_attempts(accounts, ("second", str(user["_id"]), MOST))
    if not offered(settings) or not is_on(user):
        return False
    code, second = _plain(given), user["second_step"]
    if len(code) == 6 and code.isascii() and code.isdigit():
        step = step_of(app_secret(settings, user["_id"], second["number"]), code)
        return step is not None and await accounts.use_step(user["_id"], step)
    return await accounts.use_spare(user["_id"], fingerprint(settings, user["_id"], code))


async def confirm_code(
    accounts: AccountData, settings: Settings, user_id: UUID, given: str | None
) -> None:
    """Before something important. Does nothing for somebody without a second step."""
    user = await accounts.about_user(user_id)
    if user is None or not is_on(user):
        return
    if not given or not await code_fits(accounts, settings, user, given):
        raise wrong_code()
