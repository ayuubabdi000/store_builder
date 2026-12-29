"""Shows a preview to its owner and nobody else (FR-031).

A program of its own, on another web address than the workspace, so that the code of a store can
never use the owner's session. Start from apps/api:
uv run uvicorn store_builder.previews.gateway:create_gateway --factory --port 8001
"""

import asyncio
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, Request, Response

from store_builder.commerce.shop_api import PREFIX as SHOP_API
from store_builder.core.config import Settings, get_settings
from store_builder.core.database import (
    AccountData,
    DatabaseUnavailable,
    HostedData,
    SignData,
    StoreData,
    connect,
    require_replica_set,
)
from store_builder.core.errors import AppError, error_response
from store_builder.core.logging import configure_logging
from store_builder.health.signs import keep_signs
from store_builder.previews import pages
from store_builder.previews.links import LASTS, Kind, Pass, Signer
from store_builder.previews.running import AllBusy, Previews
from store_builder.sandbox.provider import SandboxProvider, open_sandboxes
from store_builder.trust.line import lines

logger = logging.getLogger(__name__)
COOKIE = "__Host-preview"  # browsers accept this name only from this exact address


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
    shop = re.compile(r"([a-z0-9-]{1,63})\." + re.escape(urlsplit(settings.shops_origin).netloc))
    workspace = settings.workspace_origin
    used: dict[UUID, float] = {}  # links that were opened, until they expire

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        client = connect(settings.mongodb_uri.get_secret_value())
        try:
            await require_replica_set(client)
            app.state.accounts = AccountData(client[settings.mongodb_database])
            app.state.hosted = HostedData(client[settings.mongodb_database])
            signs = SignData(client[settings.mongodb_database])
            alive = asyncio.create_task(keep_signs(signs, "previews"))
            logger.info("preview gateway started")
            try:
                yield
            finally:
                alive.cancel()
                await asyncio.wait({alive})
        finally:
            await previews.close()
            await client.close()

    app = FastAPI(lifespan=lifespan, openapi_url=None)

    def private(response: Response) -> Response:
        response.headers["X-Robots-Tag"] = "noindex"
        return response

    def note(status: int, title: str, text: str, *, refresh: bool = False) -> Response:
        return private(pages.note(status, title, text, workspace, refresh=refresh))

    async def allowed(request: Request, kind: Kind, text: str) -> Visit | None:
        """Everything is checked on every visit, so nothing stays open by mistake."""
        host = address.fullmatch(request.headers.get("host", ""))
        permission = signer.read(kind, text)
        if host is None or permission is None or permission.workspace_id != UUID(host[1]):
            return None
        accounts: AccountData = request.app.state.accounts
        user = await accounts.find_session_user(
            bytes.fromhex(permission.session), datetime.now(UTC)
        )
        if user is None or user["_id"] != permission.user_id:
            return None
        owned = await accounts.find_workspace(permission.workspace_id, permission.user_id)
        return Visit(permission, accounts.open_store(owned)) if owned else None

    @app.exception_handler(DatabaseUnavailable)
    async def away(request: Request, _: Exception) -> Response:
        # Otherwise a page that waits for its store would stay an error for good.
        return private(pages.one_moment(request, workspace))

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
        """Asked before the address of a preview or a store gets a certificate. There are only 50
        a week, so made-up addresses must not use them."""
        accounts: AccountData = request.app.state.accounts
        hosted: HostedData = request.app.state.hosted
        if host := address.fullmatch(domain):
            real = await accounts.has_version(UUID(host[1]))
        elif host := shop.fullmatch(domain):
            real = await hosted.find_shown(host[1]) is not None
        elif settings.own_addresses == "on":
            # Proven, and leading here. Anybody else's would only use up the free ones.
            real = await hosted.store_at(domain.lower()) is not None
        else:
            real = False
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
        answer = Response(status_code=303, headers=headers)
        return private(pages.protected(answer, pages.OWN_POLICY + workspace))

    @app.api_route(f"{SHOP_API}/{{path:path}}", methods=["GET", "PUT", "POST", "DELETE"])
    async def no_shopping(path: str) -> Response:
        """The store's own code is not asked. Its pages say that this is only a preview."""
        closed = AppError(
            403, "preview", "The cart opens when this store is published.", "Publish it first."
        )
        return private(error_response(closed))

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    async def show(request: Request) -> Response:
        visit = await allowed(request, "view", request.cookies.get(COOKIE, ""))
        if visit is None:
            return refused()
        if request.url.path.startswith("/-/"):
            text = "Shoppers can use it once your store is published."
            return note(404, "This is only a preview", text)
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
        return private(
            await pages.store_page(
                preview,
                request,
                workspace,
                "private, max-age=1800",
                lines(privacy=bool(settings.terms_version), links=False),
            )
        )

    return app
