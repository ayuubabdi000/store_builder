"""Publishes stores on Store Builder's own server.

Nothing is uploaded. The program in gateway.py sees in the database which versions are wanted, and
starts each one in a sandbox. This asks it how they are, and moves the public address.
"""

import hashlib
import hmac
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from store_builder.core.config import Settings
from store_builder.core.database import DuplicateRecord, HostedData
from store_builder.deployments.base import Built, PublishRefused, PublishUnavailable, Release

PROOF = "x-store-test"  # shows that a visit to an untested version comes from us
NOT_STARTED = 500  # the answer for a version that could not be started
MOST_PAGE = 5_000_000  # characters


def proof(settings: Settings, built_id: str) -> str:
    secret = settings.preview_signing_secret.get_secret_value().encode()
    return hmac.new(secret, f"test {built_id}".encode(), hashlib.sha256).hexdigest()


class ServerPublisher:
    name = "server"

    def __init__(
        self,
        hosted: HostedData,
        settings: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._hosted, self._settings = hosted, settings
        self._origin = urlsplit(settings.shops_origin)
        self._visitor = httpx.AsyncClient(transport=transport, timeout=30, follow_redirects=False)

    async def close(self) -> None:
        await self._visitor.aclose()

    def _address(self, name: str) -> str:
        return f"{self._origin.scheme}://{name}.{self._origin.netloc}"

    async def find(self, project: str, deployment_id: UUID) -> Built | None:
        return None  # `create` can be repeated, so there is nothing to look for

    async def create(self, release: Release) -> Built:
        built_id = release.deployment_id.hex
        return Built(built_id, self._address(built_id), "building")

    async def read(self, built_id: str) -> Built:
        address = self._address(built_id)
        status, _ = await self.visit(address, "/store-version.json")
        if status == 200:
            return Built(built_id, address, "ready")
        if status == NOT_STARTED:
            return Built(built_id, address, "failed", "it could not be started")
        return Built(built_id, address, "building")

    async def make_live(self, built_id: str, name: str) -> str:
        try:
            if not await self._hosted.show(UUID(built_id), name):
                raise PublishRefused("publish_refused", "there is no such version")
        except DuplicateRecord as taken:
            raise PublishRefused("publish_refused", "the address is taken") from taken
        return self._address(name)

    async def visit(self, address: str, path: str) -> tuple[int, str]:
        host = address.partition("://")[2]
        name = host.partition(".")[0]
        # In a rush, this visit must not wait in the line of the shoppers.
        headers = {PROOF: proof(self._settings, name)}
        inside = True
        # An untested version has no public address, so it is visited inside the server. A public
        # one is visited over the internet, like a shopper does, to prove that this works too.
        if len(name) == 32 and "-" not in name:
            headers["host"] = host
        elif self._origin.scheme == "http":  # a developer's computer
            headers["host"] = host
        else:
            inside = False
        if inside:
            address = self._settings.shops_address
        try:
            response = await self._visitor.get(address + path, headers=headers)
        except httpx.HTTPError as problem:
            raise PublishUnavailable(type(problem).__name__) from problem
        return response.status_code, response.text[:MOST_PAGE]
