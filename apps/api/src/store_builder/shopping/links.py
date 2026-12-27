"""The private link of a real order (FR-422). Nothing of it is saved.

It holds the order's ID and a seal, made with a secret of the server and for this store only.
So it cannot be guessed, and a link of one store opens nothing in another one. A new secret ends
all links.
"""

import base64
import hashlib
import hmac
from urllib.parse import urlsplit
from uuid import UUID

from store_builder.core.config import Settings

SEAL = 16  # bytes


def _seal(settings: Settings, store_id: UUID, order_id: UUID) -> bytes:
    secret = settings.preview_signing_secret.get_secret_value().encode()
    # With a purpose of its own, so that no proof for something else can be used here.
    return hmac.digest(secret, b"order " + store_id.bytes + order_id.bytes, hashlib.sha256)[:SEAL]


def link_of(settings: Settings, store_id: UUID, order_id: UUID) -> str:
    """The last part of the address."""
    whole = order_id.bytes + _seal(settings, store_id, order_id)
    return base64.urlsafe_b64encode(whole).decode().rstrip("=")


def address_of(settings: Settings, name: str, store_id: UUID, order_id: UUID) -> str:
    """The whole address, for a message or for copying."""
    shops = urlsplit(settings.shops_origin)
    link = link_of(settings, store_id, order_id)
    return f"{shops.scheme}://{name}.{shops.netloc}/-/order/{link}"


def order_of(settings: Settings, store_id: UUID, link: str) -> UUID | None:
    """The order that a link opens, or None if anything of it was changed."""
    if len(link) != 43:
        return None
    try:
        whole = base64.b64decode(link + "=", altchars=b"-_", validate=True)
    except ValueError:
        return None
    order_id = UUID(bytes=whole[:16])
    # The whole text, because its last letter has two bits that mean nothing.
    right = link_of(settings, store_id, order_id)
    return order_id if hmac.compare_digest(link.encode(), right.encode()) else None
