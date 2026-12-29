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
from collections import Counter as Count
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, Request, Response

from store_builder.commerce.selling import takes
from store_builder.commerce.shop_api import PREFIX, protect_shop_api, shop_routes
from store_builder.core.config import Settings, get_settings
from store_builder.core.database import (
    AccountData,
    DatabaseUnavailable,
    Hosted,
    HostedData,
    SignData,
    TrustData,
    connect,
    require_replica_set,
)
from store_builder.core.errors import AppError, error_response, install_error_handlers
from store_builder.core.limits import MOST_PER_CLIENT, MOST_PER_STORE, Counter, visitor_of
from store_builder.core.logging import configure_logging
from store_builder.deployments.doors import OwnAddresses
from store_builder.deployments.server import NOT_STARTED, PROOF, proof
from store_builder.deployments.smoke import STAMP, stamp
from store_builder.deployments.visitors import Visitors, is_page, person_of, product_in
from store_builder.hosting.capacity import MAIN
from store_builder.images.sizes import public_photo
from store_builder.previews.pages import STORE_POLICY, note, one_moment, protected, store_page
from store_builder.previews.running import Preview
from store_builder.sandbox.door import DoorClosed, secrets_of
from store_builder.sandbox.provider import (
    Box,
    Program,
    RemoteSandbox,
    SandboxProvider,
    SandboxUnavailable,
    open_sandboxes,
)
from store_builder.shopping.pages import shopping_routes
from store_builder.trust.line import lines
from store_builder.trust.pages import trust_routes

logger = logging.getLogger(__name__)
PAUSE = 2.0  # seconds between looks at what is wanted
RETRY = 30.0  # seconds before a store is started again
SIGN = 20.0  # seconds between signs of life
LONGEST_CLOSED = 5 * 60.0  # seconds until a store that does not open is trouble
COUNTED = 30.0  # seconds between saving how many people came
STARTING = 2  # at once on each server, because building takes the most work
FRAMES = "'none'"
KEEP = "public, max-age=31536000, immutable"
PHOTO = re.compile(r"/images/([0-9a-f-]{36})")


class NoWay:
    """A server that cannot be reached with our settings. Its stores wait, and run nowhere else."""

    def __init__(self, reason: str) -> None:
        self._reason = reason

    @asynccontextmanager
    async def open(self, program: Program) -> AsyncIterator[Box]:
        raise SandboxUnavailable(self._reason)
        yield


def way_to(settings: Settings, one: Hosted) -> SandboxProvider:
    if not one.address:
        return NoWay("the server of this store has no address")
    try:
        secrets = secrets_of(settings.hosting_secret.get_secret_value(), str(one.server_id))
        return RemoteSandbox(one.address, secrets)
    except (DoorClosed, ValueError) as problem:
        return NoWay(str(problem))


class Shops:
    """Runs exactly the stores that the database asks for, each on the server of its place."""

    def __init__(
        self,
        hosted: HostedData,
        sandboxes: SandboxProvider,  # on the main server
        signs: SignData | None = None,
        door: Callable[[Hosted], SandboxProvider] | None = None,  # to any other one
    ) -> None:
        self._hosted, self._sandboxes, self._signs = hosted, sandboxes, signs
        self._door = door or (lambda _: NoWay("only the main server is known"))
        self._where: dict[UUID, UUID | str] = {}  # the server that each one was started on
        self._closed_since: dict[UUID, float] = {}  # published stores that are not open
        self._signed = 0.0
        self._running: dict[UUID, Preview] = {}
        self._started: dict[UUID, float] = {}
        self._leaving: set[asyncio.Task[None]] = set()

    def get(self, deployment_id: UUID) -> Preview | None:
        return self._running.get(deployment_id)

    async def arrange(self) -> None:
        wanted = await self._hosted.wanted()
        self._note_closed(wanted)
        # Also one whose store has got another place. From now on shoppers reach only the new one.
        right = {(one.deployment_id, one.server_id) for one in wanted}
        for gone in [key for key in self._running if (key, self._where[key]) not in right]:
            self._leave(self._running.pop(gone))
            del self._started[gone], self._where[gone]
        # One server that is slow does not hold up the stores of the others.
        starting = Count(
            self._where[key] for key, one in self._running.items() if one.state == "starting"
        )
        for one in sorted(wanted, key=lambda one: not one.live):  # published stores first
            found = self._running.get(one.deployment_id)
            if found and found.state in ("starting", "ready"):
                continue
            if found and found.state == "failed" and not one.live:
                continue  # its publish job is told, and gives up
            if found and time.monotonic() - self._started[one.deployment_id] < RETRY:
                continue
            if starting[one.server_id] >= STARTING:
                continue
            starting[one.server_id] += 1
            self._started[one.deployment_id] = time.monotonic()
            mark = stamp(one.public_id, str(one.version_id))
            self._where[one.deployment_id] = one.server_id
            there = self._sandboxes if one.server_id == MAIN else self._door(one)
            self._running[one.deployment_id] = Preview(
                there, one.store, one.version_id, "shop", {f"public/{STAMP}": mark}
            )

    def _note_closed(self, wanted: list[Hosted]) -> None:
        now = time.monotonic()
        closed = {}
        for one in wanted:
            found = self._running.get(one.deployment_id)
            if one.live and not (found and found.state == "ready"):
                closed[one.deployment_id] = self._closed_since.get(one.deployment_id, now)
        self._closed_since = closed

    async def _sign(self) -> None:
        """Only after a good look, so that a program that cannot work counts as stopped."""
        now = time.monotonic()
        if self._signs is None or (self._signed and now - self._signed < SIGN):
            return
        late = any(now - since > LONGEST_CLOSED for since in self._closed_since.values())
        await self._signs.leave("shops", datetime.now(UTC), ["stores"] if late else [])
        self._signed = now

    def _leave(self, preview: Preview) -> None:
        preview.task.cancel()
        self._leaving.add(preview.task)
        preview.task.add_done_callback(self._leaving.discard)

    async def keep_arranged(self, pause: float) -> None:
        while True:
            try:
                await self.arrange()
                await self._sign()
            except Exception:  # stores that run go on, whatever happens
                logger.exception("could not look for published stores")
            await asyncio.sleep(pause)

    async def close(self) -> None:
        for one in self._running.values():
            self._leave(one)
        await asyncio.gather(*self._leaving, return_exceptions=True)


async def keep_counted(visitors: Visitors, hosted: HostedData, pause: float = COUNTED) -> None:
    while True:
        await asyncio.sleep(pause)
        try:
            await visitors.save(hosted)
        except Exception:  # the sums wait for the next time
            logger.exception("could not save how many people came")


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

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        client = connect(settings.mongodb_uri.get_secret_value())
        try:
            await require_replica_set(client)
            app.state.hosted = HostedData(client[settings.mongodb_database])
            app.state.trust = TrustData(client[settings.mongodb_database])
            app.state.accounts = AccountData(client[settings.mongodb_database])
            signs = SignData(client[settings.mongodb_database])
            here = sandboxes or open_sandboxes(settings)
            shops = Shops(app.state.hosted, here, signs, lambda one: way_to(settings, one))
            app.state.shops = shops
            app.state.visitors = Visitors()
            keeping = asyncio.create_task(shops.keep_arranged(pause))
            counting = asyncio.create_task(keep_counted(app.state.visitors, app.state.hosted))
            logger.info("shops started")
            try:
                yield
            finally:
                for task in (keeping, counting):
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
                with suppress(Exception):  # the last sums, if the database is still there
                    await app.state.visitors.save(app.state.hosted)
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
    async def health() -> dict[str, str]:
        return {"status": "ok"}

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
            found = await app.state.hosted.find_shown(name)
            if found is None:
                return nothing_here()
            if await app.state.hosted.is_closed(name):
                return note(404, "This store is closed", "Please come back another time.", FRAMES)
            visitor = visitor_of(request)
            if visitor and not visits.allows(f"visitor {visitor}", MOST_PER_CLIENT):
                return note(429, "Too many visits", "Try again in a minute.", FRAMES)
            if not visits.allows(name, MOST_PER_STORE):
                return note(429, "This store is very busy", "Try again in a minute.", FRAMES)
            deployment_id = found
            # Smaller than what the store itself would send, also in stores from before (006).
            if photo := PHOTO.fullmatch(request.url.path):
                shop = await app.state.hosted.open_shop(name)
                if shop:
                    data = await public_photo(shop, photo[1], request.query_params.get("w"))
                    headers = {"Cache-Control": "public, max-age=86400"}
                    kept = Response(data, headers=headers, media_type="image/webp")
                    return protected(kept, STORE_POLICY + FRAMES)
            # Where a real order begins. A store's own page for it is only made for tests.
            if request.url.path == "/checkout":
                shop = await app.state.hosted.open_shop(name)
                if shop and await takes(shop) != "tests":
                    leading = Response(status_code=303, headers={"Location": "/-/order"})
                    return protected(leading, STORE_POLICY + FRAMES)
        store = app.state.shops.get(deployment_id)
        if store and store.state == "ready":
            answer = await store_page(
                store, request, FRAMES, KEEP, lines(privacy=bool(settings.terms_version))
            )
            if not testing and answer.status_code == 200 and request.method == "GET":
                note_page(app.state.visitors, store.store_id, request)
            return answer
        if testing and store and store.state == "failed":
            return note(NOT_STARTED, "It could not be started", "", FRAMES)
        return note(503, "This store is opening", "It takes a moment.", FRAMES, refresh=True)

    return app
