"""Passes a page on from a store in a sandbox. Whatever the store says is untrusted."""

import html
import logging
import re
import secrets
from collections.abc import Mapping

from fastapi import Request, Response

from store_builder.previews.running import PageFailed, Preview
from store_builder.trust.line import Lines, with_line

logger = logging.getLogger(__name__)
# What a store may learn about a visit. Never cookies or addresses.
ASKED = (
    "accept",
    "accept-language",
    "rsc",
    "next-router-state-tree",
    "next-router-prefetch",
    "next-router-segment-prefetch",
    "next-url",
)
ANSWERED = ("content-type", "vary", "x-nextjs-postponed", "x-nextjs-stale-time")
# The last word says who may show it in a frame, and is added by the program that uses this.
STORE_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors "
)
OWN_POLICY = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors "
NOTE = """<!doctype html><html lang="{language}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>{title}</title>
<style>body{{margin:0;min-height:100vh;display:grid;place-content:center;gap:.5rem;padding:1.5rem;
box-sizing:border-box;text-align:center;font:1rem/1.5 system-ui,sans-serif;color:#26302c;
background:#f6f7f5}}h1{{font-size:1.25rem;margin:0}}p{{margin:0}}</style>
<h1>{title}</h1><p>{text}</p></html>"""


def protected(response: Response, policy: str) -> Response:
    response.headers["Content-Security-Policy"] = policy
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers.setdefault("Cache-Control", "no-store")
    return response


# While very many people are in a store at once (015, FR-1413).
LINE = {
    "en": (
        "Many people are here right now",
        "This page opens by itself in a moment. Please leave it open.",
    ),
    "so": (
        "Dad badan ayaa hadda halkan jooga",
        "Boggan keligiis ayuu furmi doonaa daqiiqad gudaheed. Fadlan ha xirin.",
    ),
}


def note(
    status: int,
    title: str,
    text: str,
    frames: str,
    *,
    refresh: bool | int = False,
    language: str = "en",
) -> Response:
    """A page of our own, instead of the store's. `refresh` is after how many seconds."""
    page = NOTE.format(title=html.escape(title), text=html.escape(text), language=language)
    seconds = 2 if refresh is True else refresh
    headers = {"Refresh": str(seconds)} if seconds else {}
    return protected(Response(page, status, headers, "text/html"), OWN_POLICY + frames)


def in_line(language: str, frames: str) -> Response:
    """Everybody comes back at another moment, and search engines are told to come later."""
    title, text = LINE[language]
    seconds = 4 + secrets.randbelow(5)
    answer = note(503, title, text, frames, refresh=seconds, language=language)
    answer.headers["Retry-After"] = "30"
    return answer


def one_moment(request: Request, frames: str) -> Response:
    """While the database does not answer. A page that only shows something loads itself again."""
    logger.warning("the database does not answer", extra={"path": request.url.path})
    if request.method in ("GET", "HEAD"):
        text = "This page loads again by itself."
        return note(503, "One moment", text, frames, refresh=True)
    return note(503, "That did not work", "Go back, and press the button again.", frames)


def target_of(request: Request) -> str:
    """As it was asked for: words in an address may have signs of their own, such as a question
    mark."""
    path = request.scope.get("raw_path", b"").partition(b"?")[0].decode("ascii", "replace")
    return (path or request.url.path) + (f"?{request.url.query}" if request.url.query else "")


async def store_page(
    preview: Preview,
    request: Request,
    frames: str,
    keep: str,
    added: Lines,
    asked: Mapping[str, str] | None = None,
) -> Response:
    """`keep` is how long a browser may keep files that never change. `added` is our own line.
    `asked` is what the store learns about the visit, if that is less than usual."""
    target = target_of(request)
    if asked is None:
        asked = {name: request.headers[name] for name in ASKED if name in request.headers}
    headers = dict(asked)
    # A store does not know where it is shown. Messengers need the whole address of a picture.
    scheme = (
        "http" if request.url.hostname and request.url.hostname.endswith("localhost") else "https"
    )
    headers["x-store-address"] = f"{scheme}://{request.headers.get('host', '')}"
    try:
        page = await preview.read(request.method, target, headers)
    except PageFailed as problem:
        logger.warning("no page from a store", extra={"reason": str(problem)})
        return note(502, "This page did not load", "Load it again in a moment.", frames)
    kept = {name: page.headers[name] for name in ANSWERED if name in page.headers}
    place = page.headers.get("location", "")
    if 300 <= page.status < 400 and re.match(r"/(?![/\\])", place):
        kept["location"] = place  # never to another site
    if page.status == 200 and request.url.path.startswith("/_next/static/"):
        kept["cache-control"] = keep
    body = page.body
    if page.status == 200 and page.headers.get("content-type", "").startswith("text/html"):
        body = with_line(body, added)
    return protected(Response(body, page.status, kept), STORE_POLICY + frames)
