"""Reads a form with photos, as a browser sends it without any script (006, FR-525)."""

import asyncio
import re
from dataclasses import dataclass, field

from fastapi import Request
from PIL import Image

from store_builder.images.files import BadPicture, decode, to_webp

MOST_PHOTOS = 3
MOST_OF_ONE = 10 * 1024 * 1024
MOST_BYTES = MOST_PHOTOS * MOST_OF_ONE + 100_000
MOST_FIELD = 10_000  # letters of a text
WIDEST = 1600
KIND = re.compile(r'multipart/form-data;.*?boundary="?([^";,\s]{1,70})"?', re.IGNORECASE)
NAME = re.compile(rb'name="([^"\r\n]{1,60})"')
FILE = re.compile(rb'filename="([^"\r\n]*)"')
# Photos need much memory, so only one form with them is read at a time, for all stores.
_reading = asyncio.Semaphore(1)


class TooLarge(Exception):
    """More than can be read at all."""


@dataclass
class Sent:
    fields: dict[str, str] = field(default_factory=dict)
    files: list[bytes] = field(default_factory=list)


def has_files(request: Request) -> bool:
    return KIND.match(request.headers.get("content-type", "")) is not None


def split(body: bytes, boundary: bytes, most_fields: int) -> Sent:
    """Anything strange is left out. It then looks like a field that is missing."""
    sent = Sent()
    for part in (b"\r\n" + body).split(b"\r\n--" + boundary)[1 : most_fields + 1]:
        if part.startswith(b"--"):
            break
        head, found, content = part.removeprefix(b"\r\n").partition(b"\r\n\r\n")
        name = NAME.search(head)
        if not found or not name:
            continue
        if FILE.search(head):
            if content:  # an empty one means that nothing was chosen
                sent.files.append(content)
        elif len(content) <= MOST_FIELD:
            sent.fields[name[1].decode(errors="replace")] = content.decode(errors="replace")
    return sent


async def read(request: Request, most_fields: int) -> tuple[dict[str, str], list[bytes], str]:
    """The fields, clean photos, and what is wrong with one of them, if anything is.

    The place where a photo was taken and everything else that is hidden in it is gone, because
    each one is drawn again.
    """
    kind = KIND.match(request.headers.get("content-type", ""))
    size = request.headers.get("content-length", "")
    if kind is None or not re.fullmatch(r"\d{1,9}", size) or int(size) > MOST_BYTES:
        raise TooLarge
    async with _reading:
        body = bytearray()
        async for piece in request.stream():
            body += piece
            if len(body) > MOST_BYTES:
                raise TooLarge
        sent = await asyncio.to_thread(split, bytes(body), kind[1].encode(), most_fields)
        del body
        if len(sent.files) > MOST_PHOTOS:
            return sent.fields, [], "photos_many"
        clean = []
        for one in sent.files:
            try:
                clean.append(await asyncio.to_thread(_clean, one))
            except BadPicture:
                return sent.fields, [], "photos_bad"
        return sent.fields, clean, ""


def _clean(data: bytes) -> bytes:
    picture = decode(data, MOST_OF_ONE)
    picture.thumbnail((WIDEST, WIDEST), Image.Resampling.LANCZOS)
    return to_webp(picture)
