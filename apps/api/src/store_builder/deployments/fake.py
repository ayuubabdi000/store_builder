"""Pretends to be a hosting service, for development and tests. Nothing goes online."""

import json
from dataclasses import replace
from html import escape
from uuid import UUID

import httpx

from store_builder.deployments.base import Built, PublishRefused, PublishUnavailable, Release

ENDING = ".example.test"  # an ending that can never exist on the internet


class FakePublisher:
    """Its stores read the public catalog like real ones, so a closed catalog fails the test."""

    name = "fake"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._client = httpx.AsyncClient(transport=transport, timeout=10)
        self.releases: dict[str, Release] = {}
        self.built: dict[str, Built] = {}
        self.live: dict[str, str] = {}  # public name: which build it shows

    async def close(self) -> None:
        await self._client.aclose()

    async def find(self, project: str, deployment_id: UUID) -> Built | None:
        return self.built.get(f"fake-{deployment_id.hex}")

    async def create(self, release: Release) -> Built:
        built_id = f"fake-{release.deployment_id.hex}"
        self.releases[built_id] = release
        self.built[built_id] = Built(built_id, f"https://{built_id}{ENDING}", "building")
        return self.built[built_id]

    async def read(self, built_id: str) -> Built:
        if built_id not in self.built:
            raise PublishRefused("publish_refused", "there is no such build")
        self.built[built_id] = replace(self.built[built_id], state="ready")
        return self.built[built_id]

    async def make_live(self, built_id: str, name: str) -> str:
        self.live[name] = built_id
        return f"https://{name}{ENDING}"

    async def visit(self, address: str, path: str) -> tuple[int, str]:
        name = address.removeprefix("https://").removesuffix(ENDING)
        release = self.releases.get(self.live.get(name, name))
        if release is None:
            return 404, ""
        if path == "/store-version.json":
            return 200, release.files["public/store-version.json"].decode()
        brand = json.loads(release.files["store.config.json"])["brand"]["name"]
        settings = release.settings
        catalog = f"{settings['STORE_API_URL']}/storefront/v1/stores/{settings['STORE_PUBLIC_ID']}"
        try:
            answer = await self._client.get(f"{catalog}/products")
        except httpx.HTTPError as problem:
            raise PublishUnavailable(type(problem).__name__) from problem
        if answer.status_code != 200:
            return 500, ""
        slug = path.removeprefix("/products/")
        names = [p["name"] for p in answer.json() if slug in (p["slug"], path)]
        if any("offline" in name.lower() for name in names):
            return 500, ""  # lets a test see a failure
        return (200 if names else 404), escape(" ".join([brand, *names]))
