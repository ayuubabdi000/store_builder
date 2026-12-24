"""T005: test a Vercel build before shoppers see it, through the API only.

It uses the same code as Store Builder, with a page of one line, and never deletes anything.
The token is read from VERCEL_TOKEN in .env and never shown. Run from apps/api:
    uv run python ../../experiments/vercel/run.py

Some internet providers cannot reach the usual addresses of *.vercel.app, so pages are opened
through another public entry of Vercel. The host name and the certificate check stay the same.
"""

import asyncio
import json
import time
from uuid import uuid4

import httpx

from store_builder.core.config import get_settings
from store_builder.deployments.base import Built, PublishUnavailable, Release
from store_builder.deployments.vercel import ENDING, VercelPublisher

NAME = f"store-builder-test-{uuid4().hex[:8]}"
PUBLIC = f"{NAME}-live"  # the address that shoppers would get
PACKAGE = {
    "name": "store-builder-test",
    "private": True,
    "scripts": {"build": "next build"},
    "dependencies": {"next": "16.5.3", "react": "19.3.1", "react-dom": "19.3.1"},
}
LAYOUT = """export default function Layout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
"""
PAGE = """export const dynamic = "force-dynamic";
export default function Page() {
  return <p>{"VERSION with setting " + process.env.STORE_PUBLIC_ID}</p>;
}
"""
ENTRY = "76.76.21.21"
results: list[bool] = []


class ThroughEntry(httpx.AsyncHTTPTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host.endswith(ENDING):
            request.extensions = {**request.extensions, "sni_hostname": host}
            request.url = request.url.copy_with(host=ENTRY)  # the Host header is set already
        return await super().handle_async_request(request)


def check(what: str, good: bool, note: str = "") -> None:
    results.append(good)
    print(f"{'passed' if good else 'FAILED'}: {what}{f' ({note})' if note else ''}", flush=True)


def release(version: str, *, broken: bool = False) -> Release:
    files = {
        "package.json": json.dumps(PACKAGE).encode(),
        "app/layout.jsx": LAYOUT.encode(),
        "app/page.jsx": (PAGE.replace("VERSION", version) + "}" * broken).encode(),
        "public/filler.txt": b"x" * 120_000,  # as large as a real store
    }
    return Release(uuid4(), NAME, files, {"STORE_PUBLIC_ID": "works"})


async def finish(vercel: VercelPublisher, built: Built) -> Built:
    started = time.monotonic()
    while built.state == "building" and time.monotonic() - started < 240:
        await asyncio.sleep(4)
        try:
            built = await vercel.read(built.id)
        except PublishUnavailable as problem:
            print("no clear answer, asking again:", problem)
    print(f"build: {built.state} after {time.monotonic() - started:.0f} s {built.reason}")
    return built


async def shows(vercel: VercelPublisher, address: str, text: str) -> tuple[bool, str]:
    """Whether the page shows the text within 20 seconds, and the last answer."""
    status = 0
    for _ in range(10):
        try:
            status, page = await vercel.visit(address, "/")
            if status == 200 and text in page:
                return True, "200"
        except PublishUnavailable:
            pass
        await asyncio.sleep(2)
    return False, f"last answer {status}"


async def main() -> None:
    settings = get_settings()
    token = settings.vercel_token.get_secret_value()
    vercel = VercelPublisher(token, settings.vercel_team_id, ThroughEntry(retries=2))
    try:
        print(f"project {NAME}")
        first = release("one")
        one = await finish(vercel, await vercel.create(first))
        check("the first version is built", one.state == "ready")
        check(
            "it opens at its own address without signing in",
            *await shows(vercel, one.address, "one with setting works"),
        )
        found = await vercel.find(NAME, first.deployment_id)
        check("a lost build can be found again", bool(found and found.id == one.id))
        for host in (NAME, PUBLIC):
            status, _ = await vercel.visit(f"https://{host}{ENDING}", "/")
            check(f"nothing is public yet at {host}{ENDING}", status == 404, f"answer {status}")

        live = await vercel.make_live(one.id, PUBLIC)
        check("the public address shows version one", *await shows(vercel, live, "one with"))
        check("going live can be repeated", await vercel.make_live(one.id, PUBLIC) == live)

        waiting = [await vercel.create(release("two"))]
        waiting.append(await vercel.create(release("three", broken=True)))
        two, three = await asyncio.gather(*(finish(vercel, built) for built in waiting))
        check("a broken version fails", three.state == "failed", three.reason)
        check("version two is built", two.state == "ready")
        check("version two can be tested first", *await shows(vercel, two.address, "two with"))
        check("shoppers still see version one", *await shows(vercel, live, "one with"))
        await vercel.make_live(two.id, PUBLIC)
        check("the public address moves to version two", *await shows(vercel, live, "two with"))
        await vercel.make_live(one.id, PUBLIC)
        check("it can move back to version one", *await shows(vercel, live, "one with"))
    finally:
        await vercel.close()
    print(f"{sum(results)} of {len(results)} checks passed")


if __name__ == "__main__":
    asyncio.run(main())
