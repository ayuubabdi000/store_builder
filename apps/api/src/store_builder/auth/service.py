"""Registration, sign-in, and sessions."""

import asyncio
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from pydantic import BaseModel

from store_builder.core.database import AccountData, DuplicateRecord, Language, Record
from store_builder.core.errors import AppError

SESSION_LENGTH = timedelta(days=7)
ATTEMPT_WINDOW = timedelta(minutes=15)

_hasher = PasswordHasher()
# Checked when an email is unknown, so that the answer takes as long as for a real account.
_UNKNOWN_USER_HASH = _hasher.hash(secrets.token_urlsafe())
# Each check uses 64 MB of memory, so only a few may run together.
_hashing = asyncio.Semaphore(4)


class User(BaseModel):
    id: UUID
    email: str
    terms_needed: bool = False  # there are terms in force that this person has not agreed to
    blocked: str | None = None  # why the operator blocked this account


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def _matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def attempt_key(kind: str, value: str, window: str) -> bytes:
    return hashlib.sha256(f"{kind}\n{value}\n{window}".encode()).digest()


async def limit_attempts(accounts: AccountData, *limits: tuple[str, str, int]) -> None:
    """Each limit is (kind, value, most attempts allowed in 15 minutes)."""
    now = datetime.now(UTC)
    seconds = int(ATTEMPT_WINDOW.total_seconds())
    window = int(now.timestamp()) // seconds
    for kind, value, allowed in limits:
        key = attempt_key(kind, value, str(window))
        if await accounts.count_attempt(key, now + ATTEMPT_WINDOW) > allowed:
            raise AppError(
                429,
                "too_many_attempts",
                "There have been too many attempts.",
                "Wait 15 minutes, then try again.",
            )


def closed() -> AppError:
    """The same for everybody without an invitation, so it never says who has an account."""
    return AppError(
        403,
        "sign_up_closed",
        "You need an invitation to make an account.",
        "If you have an account already, sign in. If not, ask the person who runs Store Builder.",
    )


async def hash_password(password: str) -> str:
    async with _hashing:
        return await asyncio.to_thread(_hasher.hash, password)


async def new_user(
    email: str, password: str, language: Language, terms: str | None = None
) -> Record:
    now = datetime.now(UTC)
    return {
        **({"terms": [{"version": terms, "agreed_at": now}]} if terms else {}),
        "_id": uuid4(),
        "email": email,
        "password_hash": await hash_password(password),
        "language": language,
        "created_at": now,
    }


async def register(
    accounts: AccountData,
    email: str,
    password: str,
    language: Language = "en",
    terms: str | None = None,
) -> User:
    if await accounts.find_user_by_email(email):
        raise closed()
    record = await new_user(email, password, language, terms)
    try:
        await accounts.create_user(record)
    except DuplicateRecord:
        raise closed() from None
    return User(id=record["_id"], email=email)


async def password_fits(record: Record | None, password: str) -> bool:
    """Takes as long without an account."""
    password_hash = record["password_hash"] if record else _UNKNOWN_USER_HASH
    async with _hashing:
        return await asyncio.to_thread(_matches, password_hash, password)


async def check_password(accounts: AccountData, email: str, password: str) -> User:
    record = await accounts.find_user_by_email(email)
    correct = await password_fits(record, password)
    # An account that waits for its first link looks like none at all (FR-303).
    if record is None or not correct or record.get("waiting"):
        raise AppError(
            401,
            "wrong_details",
            "That email and password do not match.",
            "Check both and try again.",
        )
    return User(id=record["_id"], email=record["email"])


def device(agent: str) -> str:
    """A few words that somebody recognizes, such as "Chrome on Android". Never the whole text."""
    browsers = (("Edg", "Edge"), ("OPR", "Opera"), ("SamsungBrowser", "Samsung Internet"),
                ("Firefox", "Firefox"), ("Chrome", "Chrome"), ("CriOS", "Chrome"),
                ("Safari", "Safari"))  # fmt: skip
    systems = (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"),
               ("Windows", "Windows"), ("Mac OS", "Mac"), ("Linux", "Linux"))  # fmt: skip
    browser = next((name for sign, name in browsers if sign in agent), "Another browser")
    system = next((name for sign, name in systems if sign in agent), "")
    return f"{browser} on {system}" if system else browser


async def start_session(accounts: AccountData, user: User, agent: str = "") -> str:
    """Returns the token for the browser. Only its hash is stored."""
    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    await accounts.create_session(
        {
            "_id": uuid4(),
            "user_id": user.id,
            "token_hash": hash_token(token),
            "created_at": now,
            "expires_at": now + SESSION_LENGTH,
            "about": device(agent),
        }
    )
    return token


async def find_user(accounts: AccountData, token: str, terms: str = "") -> User | None:
    record = await accounts.find_session_user(hash_token(token), datetime.now(UTC))
    if record is None:
        return None
    agreed = any(one["version"] == terms for one in record.get("terms", []))
    needed = bool(terms) and not agreed
    blocked = (record.get("blocked") or {}).get("reason")
    return User(id=record["_id"], email=record["email"], terms_needed=needed, blocked=blocked)


async def end_session(accounts: AccountData, token: str) -> None:
    await accounts.delete_session(hash_token(token))
