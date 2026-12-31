"""Checks every picture that comes from outside, and makes a clean copy of it.

Whatever sent it, a file is fully decoded and drawn again, so nothing hidden comes along.
"""

import io
import warnings

from PIL import Image, ImageOps, ImageStat, UnidentifiedImageError

MOST_PIXELS = 50_000_000
SMALLEST_SIDE = 100
LOGO, LOWEST_LOGO = (800, 400), 40  # a wide logo is often not high
FORMATS = ("JPEG", "PNG", "WEBP")
MOST_STORED = 1024 * 1024
FLAT = 2.0  # how little the colors of a blank picture differ


class BadPicture(Exception):
    """The text can be shown to the owner."""


def decode(data: bytes, most_bytes: int) -> Image.Image:
    """The picture on white, the right way up, without any of the file's other contents."""
    turned = _open(data, most_bytes, SMALLEST_SIDE)
    clean = Image.new("RGB", turned.size, "white")
    clean.paste(turned, mask=turned.getchannel("A"))
    return clean


def _open(data: bytes, most_bytes: int, smallest: int) -> Image.Image:
    if not data:
        raise BadPicture("Choose a photo first.")
    if len(data) > most_bytes:
        raise BadPicture(f"This photo is larger than {most_bytes // (1024 * 1024)} MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=FORMATS) as image:
                if image.width * image.height > MOST_PIXELS:
                    raise BadPicture("This photo has too many pixels.")
                if min(image.size) < smallest:
                    raise BadPicture("This photo is too small.")
                return ImageOps.exif_transpose(image).convert("RGBA")
    except UnidentifiedImageError:
        raise BadPicture("This is not a JPEG, PNG, or WebP photo.") from None
    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombWarning,
        Image.DecompressionBombError,
    ):
        raise BadPicture("This photo is damaged and could not be opened.") from None


def clean_logo(data: bytes, most_bytes: int) -> tuple[Image.Image, bytes]:
    """A logo in its own shape, with its see-through parts. Only empty edges are left out."""
    opened = _open(data, most_bytes, LOWEST_LOGO)
    seen = opened.getchannel("A").getbbox()
    if seen is None:
        raise BadPicture("This picture is empty.")
    fresh = Image.new("RGBA", opened.size)
    fresh.paste(opened)
    logo = fresh.crop(seen)
    logo.thumbnail(LOGO, Image.Resampling.LANCZOS)
    return logo, to_webp(logo)


def as_png(data: bytes, widest: int = 400) -> bytes:
    """A small copy of a logo that every email program can show."""
    with Image.open(io.BytesIO(data)) as opened:
        picture = opened.convert("RGBA")
    picture.thumbnail((widest, widest), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    picture.save(out, "PNG", optimize=True)
    return out.getvalue()


def check_generated(data: bytes, size: tuple[int, int], most_bytes: int) -> bytes:
    """A file to store, if the model returned a usable picture of the right size."""
    picture = decode(data, most_bytes)
    if picture.size != size:
        raise BadPicture("The picture has the wrong size.")
    if max(ImageStat.Stat(picture).stddev) < FLAT:
        raise BadPicture("The picture is blank.")
    return to_webp(picture)


def fit(data: bytes, size: tuple[int, int], most_bytes: int) -> bytes:
    """A supplier's photo in the size of other product pictures. Nothing is cut off."""
    picture = ImageOps.pad(decode(data, most_bytes), size, color="white")
    return to_webp(picture)


def to_webp(picture: Image.Image) -> bytes:
    for quality in (85, 70, 50, 30):
        out = io.BytesIO()
        picture.save(out, "WEBP", quality=quality)
        if out.tell() <= MOST_STORED:
            return out.getvalue()
    raise BadPicture("The picture is too large to store.")
