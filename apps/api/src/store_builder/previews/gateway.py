"""Shows a preview to its owner and nobody else (FR-031).

A program of its own, on another web address than the workspace, so that the code of a store can
never use the owner's session. Start from apps/api:
uv run uvicorn store_builder.previews.gateway:create_gateway --factory --port 8001
"""

import html
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, Request, Response

from store_builder.core.config import Settings, get_settings
from store_builder.core.database import AccountData, StoreData, connect, require_replica_set
from store_builder.core.logging import configure_logging
from store_builder.previews.links import LASTS, Kind, Pass, Signer
from store_builder.previews.running import AllBusy, PageFailed, Previews
from store_builder.sandbox.provider import SandboxProvider, open_sandboxes

logger = logging.getLogger(__name__)
COOKIE = "__Host-preview"  # browsers accept this name only from this exact address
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
STORE_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors "
)
OWN_POLICY = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors "
NOTE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>{title}</title>
<style>body{{margin:0;min-height:100vh;display:grid;place-content:center;gap:.5rem;padding:1.5rem;
box-sizing:border-box;text-align:center;font:1rem/1.5 system-ui,sans-serif;color:#26302c;
background:#f6f7f5}}h1{{font-size:1.25rem;margin:0}}p{{margin:0}}</style>
<h1>{title}</h1><p>{text}</p></html>"""


@dataclass(frozen=True)
class Visit:
    permission: Pass
    store: StoreData


def create_gateway(
    settings: Settings | None = None, sandboxes: SandboxProvider | None = None
) -> FastAPI:
    settings = settings or get_settings()
    previews = Previews(sandboxes or open_sandboxes(settings))
    signer = Signer(settings.preview_signing_secret.get_secret_value())
    address = re.compile(r"([0-9a-f]{32})\." + re.escape(urlsplit(settings.preview_origin).netloc))
    workspace = settings.workspace_origin
    used: dict[UUID, float] = {}  # links that were opened, until they expire

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        client = connect(settings.mongodb_uri.get_secret_value())
        try:
            await require_replica_set(client)
            app.state.accounts = AccountData(client[settings.mongodb_database])
            logger.info("preview gateway started")
            yield
        finally:
            await previews.close()
            await client.close()

    app = FastAPI(lifespan=lifespan, openapi_url=None)

    def protected(response: Response, policy: str) -> Response:
        response.headers["Content-Security-Policy"] = policy + workspace
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["X-Robots-Tag"] = "noindex"
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    def note(status: int, title: str, text: str, *, refresh: bool = False) -> Response:
        page = NOTE.format(title=html.escape(title), text=html.escape(text))
        headers = {"Refresh": "2"} if refresh else {}
        return protected(Response(page, status, headers, "text/html"), OWN_POLICY)

    async def allowed(request: Request, kind: Kind, text: str) -> Visit | None:
        """Everything is checked on every visit, so nothing stays open by mistake."""
        host = address.fullmatch(request.headers.get("host", ""))
        permission = signer.read(kind, text)
        if host is None or permission is None or permission.version_id != UUID(host[1]):
            return None
        accounts: AccountData = request.app.state.accounts
        user = await accounts.find_session_user(
            bytes.fromhex(permission.session), datetime.now(UTC)
        )
        if user is None or user["_id"] != permission.user_id:
            return None
        owned = await accounts.find_workspace(permission.workspace_id, permission.user_id)
        return Visit(permission, accounts.open_store(owned)) if owned else None

    def refused() -> Response:
        return note(
            403,
            "This preview is private",
            "Only the store's owner can see it. If that is you, open it again from your workspace.",
        )

    @app.get("/_health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/_certificate")
    async def certificate(domain: str, request: Request) -> Response:
        """Asked before a preview address gets a certificate. There are only 50 a week, so made-up
        addresses must not use them."""
        host = address.fullmatch(domain)
        accounts: AccountData = request.app.state.accounts
        real = host is not None and await accounts.version_exists(UUID(host[1]))
        return Response(status_code=200 if real else 404)

    @app.get("/_open/{link}")
    async def open_preview(link: str, request: Request) -> Response:
        visit = await allowed(request, "link", link)
        now = datetime.now(UTC).timestamp()
        for old in [key for key, expires in used.items() if expires < now]:
            del used[old]
        if visit is None or visit.permission.id in used:
            return refused()
        granted = visit.permission
        used[granted.id] = granted.expires
        view = signer.issue(
            "view",
            version_id=granted.version_id,
            workspace_id=granted.workspace_id,
            user_id=granted.user_id,
            session=granted.session,
        )
        try:
            previews.show(visit.store, granted.version_id, again=True)
        except AllBusy:
            pass  # the next page says so, and keeps trying
        # The workspace shows this in a frame, which is another site to the browser.
        cookie = f"{COOKIE}={view}; Path=/; Max-Age={LASTS['view']}; HttpOnly; Secure"
        headers = {"Location": "/", "Set-Cookie": f"{cookie}; SameSite=None; Partitioned"}
        return protected(Response(status_code=303, headers=headers), OWN_POLICY)

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    async def show(request: Request) -> Response:
        visit = await allowed(request, "view", request.cookies.get(COOKIE, ""))
        if visit is None:
            return refused()
        try:
            preview = previews.show(visit.store, visit.permission.version_id)
        except AllBusy:
            return note(
                503, "Waiting for a free place", "Other previews are opening.", refresh=True
            )
        if preview.state == "starting":
            text = "This takes up to a minute."
            return note(503, "Your store is opening", text, refresh=True)
        if preview.state == "failed":
            text = "Your store is safe. Go to your workspace and open the preview again."
            return note(502, "The preview could not be opened", text)
        target = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        headers = {name: request.headers[name] for name in ASKED if name in request.headers}
        try:
            page = await preview.read(request.method, target, headers)
        except PageFailed as problem:
            logger.warning("no preview page", extra={"reason": str(problem)})
            return note(502, "This page did not load", "Load it again in a moment.")
        kept = {name: page.headers[name] for name in ANSWERED if name in page.headers}
        place = page.headers.get("location", "")
        if 300 <= page.status < 400 and re.match(r"/(?![/\\])", place):
            kept["location"] = place  # never to another site
        if page.status == 200 and request.url.path.startswith("/_next/static/"):
            kept["cache-control"] = "private, max-age=1800"
        return protected(Response(page.body, page.status, kept), STORE_POLICY)

    return app
