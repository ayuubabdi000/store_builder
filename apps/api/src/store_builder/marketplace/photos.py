"""Checks a photo that an owner uploads for searching, and makes a clean copy of it."""

import hashlib
import io
import secrets
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

MOST_BYTES = 10 * 1024 * 1024
MOST_PIXELS = 50_000_000
SMALLEST_SIDE = 100
LONGEST_SIDE = 1200
FORMATS = ("JPEG", "PNG", "WEBP")


class UnsuitablePhoto(Exception):
    """The text is shown to the owner."""


def clean_photo(data: bytes) -> bytes:
    """A smaller JPEG with only the picture: no place, time, or camera details."""
    if not data:
        raise UnsuitablePhoto("Choose a photo first.")
    if len(data) > MOST_BYTES:
        raise UnsuitablePhoto("This photo is larger than 10 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=FORMATS) as image:
                if image.width * image.height > MOST_PIXELS:
                    raise UnsuitablePhoto("This photo has too many pixels.")
                if min(image.size) < SMALLEST_SIDE:
                    raise UnsuitablePhoto("This photo is too small to search with.")
                turned = ImageOps.exif_transpose(image).convert("RGBA")
    except UnidentifiedImageError:
        raise UnsuitablePhoto("This is not a JPEG, PNG, or WebP photo.") from None
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombWarning,
            Image.DecompressionBombError):  # fmt: skip
        raise UnsuitablePhoto("This photo is damaged and could not be opened.") from None
    # A new picture, so that nothing hidden in the old file comes along.
    clean = Image.new("RGB", turned.size, "white")
    clean.paste(turned, mask=turned.getchannel("A"))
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
