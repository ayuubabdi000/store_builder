"""Links that work once: for confirming, for a new password, and for an invitation (FR-302)."""

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from store_builder.auth.service import hash_token
from store_builder.core.database import AccessData, LinkKind, Record
from store_builder.core.errors import AppError

# What follows # is never sent to a server, so the key is in no record of visits.
ADDRESS = "/link#"
LASTS: dict[LinkKind, timedelta] = {
    "confirm": timedelta(hours=24),
    "password": timedelta(minutes=60),
    "new_email": timedelta(hours=24),
    "invite": timedelta(days=7),
    "join": timedelta(hours=24),
    "delete_store": timedelta(minutes=60),
}


async def make_link(
    access: AccessData,
    home: str,
    kind: LinkKind,
    email: str,
    user_id: UUID | None = None,
    message_id: UUID | None = None,
    on_store: UUID | None = None,
) -> str:
    """Only its fingerprint is saved. Nobody can see the link again."""
    key = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    link: Record = {
        "_id": uuid4(),
        "token_hash": hash_token(key),
        "kind": kind,
        "email": email,
        "created_at": now,
        "expires_at": now + LASTS[kind],
    }
    if user_id:
        link["user_id"] = user_id
    if message_id:
        link["message_id"] = message_id
    if on_store:
        link["on_store"] = on_store
    await access.add_link(link)
    return home + ADDRESS + key


def link_over() -> AppError:
    """The same for a used, an old, and an invented link."""
    return AppError(
        410,
        "link_over",
        "This link does not work any more.",
        "It works once, and only for a while. Ask for a new one.",
    )
