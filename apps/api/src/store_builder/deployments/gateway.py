"""Shows published stores to everybody, each at its own address (FR-034, FR-035).

A program of its own. It keeps every published store running in a sandbox, and also the versions
that are being tested before they go online. The database says which. Start from apps/api:
uv run uvicorn store_builder.deployments.gateway:create_shops --factory --port 8003
"""

import asyncio
import hmac
import logging
import re
import time
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager, nullcontext, suppress
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, Request, Response

from store_builder.commerce.carts import find_cart
from store_builder.commerce.selling import takes
from store_builder.commerce.shop_api import COOKIE, PREFIX, protect_shop_api, shop_routes
from store_builder.core.config import Settings, get_settings
from store_builder.core.database import (
    AccountData,
    DatabaseUnavailable,
    HostedData,
    NewsData,
    SignData,
    TrustData,
    connect,
    require_replica_set,
)
from store_builder.core.errors import AppError, error_response, install_error_handlers
from store_builder.core.limits import MOST_PER_CLIENT, MOST_PER_STORE, Counter, visitor_of
from store_builder.core.logging import configure_logging
from store_builder.deployments import kept as keeping
from store_builder.deployments.copies import Shops, way_to
from store_builder.deployments.doors import OwnAddresses
from store_builder.deployments.kept import Answer, Kept, Remembered
from store_builder.deployments.line import INSIDE, LASTS, MARK, NEW, OURS, SURE, Full, Mark, Turns
from store_builder.deployments.loads import Loads
from store_builder.deployments.server import NOT_STARTED, PROOF, proof
from store_builder.deployments.smoke import STAMP
from store_builder.deployments.visitors import Visitors, is_page, person_of, product_in
from store_builder.images.sizes import public_photo
from store_builder.previews.pages import (
    ASKED,
    STORE_POLICY,
    in_line,
    note,
    one_moment,
    protected,
    store_page,
    target_of,
)
from store_builder.previews.running import Preview
from store_builder.sandbox.provider import SandboxProvider, open_sandboxes
from store_builder.shopping.pages import shopping_routes
from store_builder.trust.line import SOMALI, Lines, lines
from store_builder.trust.pages import trust_routes

logger = logging.getLogger(__name__)
PAUSE = 2.0  # seconds between looks at what is wanted
COUNTED = 30.0  # seconds between saving how many people came
FRAMES = "'none'"
KEEP = "public, max-age=31536000, immutable"
PHOTO = re.compile(r"/images/([0-9a-f-]{36})")


def asked_of(headers: Mapping[str, str]) -> dict[str, str]:
    """What changes a page. Everybody who asks for the same gets the same copy of it, so the words
    of single browsers and languages are left out: a store has one language."""
    asked = {name: headers[name] for name in ASKED if name in headers}
    asked.pop("accept-language", None)
    asked["accept"] = "text/html" if "text/html" in asked.get("accept", "") else "*/*"
    return asked


def as_answer(response: Response) -> Answer:
    headers = {k: v for k, v in response.headers.items() if k != "content-length"}
    return Answer(response.status_code, headers, bytes(response.body))


async def keep_counted(
    visitors: Visitors,
    hosted: HostedData,
    pause: float = COUNTED,
    sweep: Callable[[], None] = lambda: None,
    loads: Loads | None = None,
) -> None:
    while True:
        await asyncio.sleep(pause)
        sweep()
        try:
            await visitors.save(hosted)
        except Exception:  # the sums wait for the next time
            logger.exception("could not save how many people came")
        try:
            if loads:
                await loads.save(hosted)
        except Exception:
            logger.exception("could not save how busy the stores are")


def note_page(visitors: Visitors, store_id: UUID, request: Request) -> None:
    """Only pages that a person opens, and never pictures or programs of a page (006, FR-518)."""
    path = request.url.path
    if path.startswith("/_next/") or "." in path.rpartition("/")[2] or not is_page(request.headers):
        return
    product = product_in(path)
    person = person_of(visitor_of(request), request.headers)
    visitors.note(store_id, person, "looked" if product else "visitors", product)


def create_shops(
    settings: Settings | None = None,
    sandboxes: SandboxProvider | None = None,
    pause: float = PAUSE,
) -> FastAPI:
    settings = settings or get_settings()
    base = re.escape(urlsplit(settings.shops_origin).netloc)
    address = re.compile(rf"([a-z0-9-]{{1,63}})\.{base}")
    visits = Counter()
    remembers = settings.traffic == "on"
    pages = Kept(keeping.clock)
    photos = Kept(keeping.clock, most=keeping.MOST_PHOTOS)
    shown = Remembered(lambda name: app.state.hosted.shown_at(name), keeping.clock)

    turns, loads = Turns(), Loads()
    mark = Mark(settings.preview_signing_secret.get_secret_value().encode())
    speaks: dict[str, str] = {}  # the language of each store, from its own pages

    def rank_of(request: Request, name: str) -> int:
        """Who has to wait first, if somebody has to."""
        given = request.headers.get(PROOF, "").encode(errors="replace")
        if given and hmac.compare_digest(given, proof(settings, name).encode()):
            return OURS
        if mark.ok(name, request.cookies.get(MARK, ""), time.time()):
            return SURE
        # Files, and the next page inside of a store that is open already.
        opens = request.headers.get("sec-fetch-dest", "document") in ("document", "iframe")
        inside = not opens or "rsc" in request.headers or request.url.path.startswith("/_next/")
        return INSIDE if inside or COOKIE in request.cookies else NEW

    async def has_cart(request: Request, name: str) -> bool:
        token = request.cookies.get(COOKIE)
        shop = await app.state.hosted.open_shop(name) if token else None
        return shop is not None and await find_cart(shop, token) is not None

    async def page_in_turn(
        request: Request, name: str, deployment_id: UUID, store: Preview, added: Lines
    ) -> Response:
        """A kept page at once, and every other one in its turn. Raises Full."""
        asked, rank, made = asked_of(request.headers), rank_of(request, name), -1
        copies = max(1, app.state.shops.ready(deployment_id))  # one may stop at this moment

        async def make() -> Answer:
            nonlocal made
            async with nullcontext() if rank == OURS else turns.take(name, rank, copies):
                began = time.monotonic()
                page = await store_page(store, request, FRAMES, KEEP, added, asked)
                made = round((time.monotonic() - began) * 1000)
            if page.headers.get("content-type", "").startswith("text/html"):
                speaks[name] = "so" if SOMALI.search(bytes(page.body)) else "en"
            return as_answer(page)

        # The number of the version is part of it, so a new one never shows an old page.
        key = (deployment_id, name, target_of(request), tuple(sorted(asked.items())))
        lasts = keeping.FILE if request.url.path.startswith("/_next/static/") else keeping.PAGE
        looked = False
        while True:
            try:
                # Without its text, an answer is of no use for others.
                one = await (
                    make() if request.method == "HEAD" else pages.get(name, key, make, lasts)
                )
                break
            except Full as full:
                if full.rank < rank:
                    continue  # it was the turn of somebody who may wait less
                if rank != INSIDE or looked or not await has_cart(request, name):
                    raise
                rank, looked = SURE, True
        answer = Response(one.body, one.status, one.headers)
        if one.status == 200:
            loads.page(store.store_id, made if made >= 0 else None)
            if rank == NEW and turns.rush(name):
                answer.set_cookie(
                    MARK, mark.make(name, time.time()), LASTS, secure=True, httponly=True,
                    samesite="lax",
                )  # fmt: skip
        return answer

    def sweep() -> None:
        pages.sweep()
        photos.sweep()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        client = connect(settings.mongodb_uri.get_secret_value())
        try:
            await require_replica_set(client)
            app.state.hosted = HostedData(client[settings.mongodb_database])
            app.state.news = NewsData(client[settings.mongodb_database])
            app.state.trust = TrustData(client[settings.mongodb_database])
            app.state.accounts = AccountData(client[settings.mongodb_database])
            signs = SignData(client[settings.mongodb_database])
            here = sandboxes or open_sandboxes(settings)
            shops = Shops(app.state.hosted, here, signs, lambda one: way_to(settings, one))
            app.state.shops = shops
            app.state.visitors = Visitors()
            app.state.turns, app.state.loads = turns, loads
            arranging = asyncio.create_task(shops.keep_arranged(pause))
            counting = asyncio.create_task(
                keep_counted(app.state.visitors, app.state.hosted, sweep=sweep, loads=loads)
            )
            logger.info("shops started")
            try:
                yield
            finally:
                for task in (arranging, counting):
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
                with suppress(Exception):  # the last sums, if the database is still there
                    await app.state.visitors.save(app.state.hosted)
                    await loads.save(app.state.hosted)
                await shops.close()
        finally:
            await client.close()

    app = FastAPI(lifespan=lifespan, openapi_url=None)
    install_error_handlers(app)
    protect_shop_api(app, settings)
    # The last one that is added is the first one that a visit meets.
    app.add_middleware(OwnAddresses, settings=settings, hosted=lambda: app.state.hosted)

    @app.exception_handler(DatabaseUnavailable)
    async def away(request: Request, _: Exception) -> Response:
        if request.url.path.startswith(PREFIX + "/"):
            problem = AppError(
                503, "unavailable", "The store does not answer.", "Try again in a moment."
            )
            return error_response(problem)
        return one_moment(request, FRAMES)

    def nothing_here() -> Response:
        return note(404, "There is no store here", "Check the address and try again.", FRAMES)

    @app.get("/_health")
    async def health() -> dict[str, str | bool]:
        # Only where this is said does the traffic test (tests/load) run.
        real_website = settings.app_env == "production" and settings.test_copy == "off"
        return {"status": "ok"} if real_website else {"status": "ok", "copy": True}

    # Answered here, and never by the code of the store.
    app.include_router(shop_routes(settings, visits))
    app.include_router(shopping_routes(settings, visits))
    app.include_router(trust_routes(settings))

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    async def show(request: Request) -> Response:
        host = address.fullmatch(request.headers.get("host", ""))
        if host is None or request.url.path.startswith("/-/"):
            return nothing_here()
        name, testing = host[1], False
        if re.fullmatch(r"[0-9a-f]{32}", name):
            given = request.headers.get(PROOF, "").encode(errors="replace")
            if not hmac.compare_digest(given, proof(settings, name).encode()):
                return nothing_here()
            deployment_id, testing = UUID(name), True
        else:
            if remembers:
                # Publishing asks for this file right after a change, and must see the new version.
                fresh = request.url.path == f"/{STAMP}"
                at = await shown.get(name, fresh=fresh)
                found, closed = (at.deployment_id, at.closed) if at else (None, False)
            else:
                found = await app.state.hosted.find_shown(name)
                closed = found is not None and await app.state.hosted.is_closed(name)
            if found is None:
                return nothing_here()
            if closed:
                return note(404, "This store is closed", "Please come back another time.", FRAMES)
            visitor = visitor_of(request)
            if visitor and not visits.allows(f"visitor {visitor}", MOST_PER_CLIENT):
                return note(429, "Too many visits", "Try again in a minute.", FRAMES)
            if not remembers and not visits.allows(name, MOST_PER_STORE):
                return note(429, "This store is very busy", "Try again in a minute.", FRAMES)
            deployment_id = found
            # Smaller than what the store itself would send, also in stores from before (006).
            if photo := PHOTO.fullmatch(request.url.path):
                wish = request.query_params.get("w")

                async def read_photo() -> Answer:
                    shop = await app.state.hosted.open_shop(name)
                    if not shop:
                        return Answer(404, {}, b"")
                    return Answer(200, {}, await public_photo(shop, photo[1], wish))

                if remembers:
                    data = await photos.get(name, (photo[1], wish), read_photo, keeping.PHOTO)
                else:
                    data = await read_photo()
                if data.status == 200:
                    headers = {"Cache-Control": "public, max-age=86400"}
                    kept = Response(data.body, headers=headers, media_type="image/webp")
                    return protected(kept, STORE_POLICY + FRAMES)
            # Where a real order begins. A store's own page for it is only made for tests.
            if request.url.path == "/checkout":
                shop = await app.state.hosted.open_shop(name)
                if shop and await takes(shop) != "tests":
                    leading = Response(status_code=303, headers={"Location": "/-/order"})
                    return protected(leading, STORE_POLICY + FRAMES)
        store = app.state.shops.get(deployment_id)
        if store and store.state == "ready":
            added = lines(privacy=bool(settings.terms_version))
            if remembers and not testing:
                try:
                    answer = await page_in_turn(request, name, deployment_id, store, added)
                except Full:
                    loads.waited(store.store_id)
                    return in_line(speaks.get(name, "en"), FRAMES)
            else:
                answer = await store_page(store, request, FRAMES, KEEP, added)
            if not testing and answer.status_code == 200 and request.method == "GET":
                note_page(app.state.visitors, store.store_id, request)
            return answer
        if testing and store and store.state == "failed":
            return note(NOT_STARTED, "It could not be started", "", FRAMES)
        return note(503, "This store is opening", "It takes a moment.", FRAMES, refresh=True)

    return app
