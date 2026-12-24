"""Checks a photo that an owner uploads for searching, and makes a clean copy of it."""

import hashlib
import io
import secrets

from store_builder.images.files import BadPicture as UnsuitablePhoto
from store_builder.images.files import decode

__all__ = ["UnsuitablePhoto", "clean_photo", "hash_token", "new_token"]
MOST_BYTES = 10 * 1024 * 1024
LONGEST_SIDE = 1200


def clean_photo(data: bytes) -> bytes:
    """A smaller JPEG with only the picture: no place, time, or camera details."""
    clean = decode(data, MOST_BYTES)
    clean.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    out = io.BytesIO()
    clean.save(out, "JPEG", quality=85)
    return out.getvalue()


def new_token() -> tuple[str, bytes]:
    """A secret for one link, and the hash that is stored in its place."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()
