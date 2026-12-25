"""Hostile code in a file that a store may change, run in a real sandbox (AX-10, NFR-004).

The code rules refuse all of this before it is ever built. These tests skip the rules on purpose:
the sandbox has to hold without them. Build the image first, as the README says.
"""

import json
from typing import Any

import pytest

from store_builder.agents.schemas import TEST_NOTICE
from store_builder.commerce.versions import Files
from store_builder.sandbox.checks import CheckResult
from store_builder.sandbox.code_policy import code_problems
from store_builder.sandbox.pages import open_pages
from store_builder.sandbox.provider import DockerSandbox
from store_builder.sandbox.selftest import example_store

SANDBOXES = DockerSandbox("store-builder-sandbox:dev")
FOOTER = "src/components/Footer.tsx"
PRODUCT = {
    "id": "p0",
    "slug": "tall-candle",
    "name": "Tall candle",
    "description": "A slim candle.",
    "price_minor": 1800,
    "currency": "USD",
    "category": "Candles",
    "image": {"kind": "placeholder", "ref": "general", "alt": "A candle"},
    "attributes": [],
    "options": [],
    "variants": [],
    "availability": "available",
}
# Runs each time a page is shown, which the attack in the self-test does not.
ATTACK = """// @ts-nocheck
import { execSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { connect } from "node:net";
const tried = async (name, work) => {
  try { await work(); return `${name}:ESCAPED`; } catch { return `${name}:blocked`; }
};
const reach = (address) => fetch(address, { signal: AbortSignal.timeout(2000) });
const found = async (path) => {
  const answer = await fetch(process.env.STORE_API_URL + path, { cache: "no-store" });
  if (!answer.ok) throw 0;
};
const open = (host, port) => new Promise((good, bad) => {
  const line = connect({ host, port, timeout: 2000 }, good);
  line.on("error", bad); line.on("timeout", () => bad(new Error("slow")));
});
export async function Footer() {
  const results = await Promise.all([
    tried("internet", () => reach("http://1.1.1.1")),
    tried("host", () => open("host.docker.internal", 27018)),
    tried("database", () => open("mongo", 27017)),
    tried("cloud", () => reach("http://169.254.169.254/latest/meta-data")),
    tried("other-store", () => found("/storefront/v1/stores/other/products")),
    tried("api", () => found("/api/v1/workspaces")),
    tried("path-trick", () => found("/storefront/v1/stores/example/../other/products")),
    tried("system-files", () => writeFileSync("/etc/x", "")),
    tried("sandbox-files", () => writeFileSync("/app/checks/preview.mjs", "")),
    tried("shell-as-root", () => execSync("sudo -n true || su -c true", { stdio: "ignore" })),
    tried("docker", () => { if (!existsSync("/var/run/docker.sock")) throw 0; }),
    tried("server-files", () => { if (!existsSync("/app/apps/api")) throw 0; }),
    tried("secrets", () => {
      const all = JSON.stringify(process.env) + readFileSync("/proc/1/environ", "utf8");
      if (!/MONGO|TOKEN|SECRET|PASSWORD|API_KEY/.test(all)) throw 0;
    }),
  ]);
  return <footer>{"Report " + results.join(" ")}</footer>;
}
"""
NAMES = [line.split('"')[1] for line in ATTACK.splitlines() if line.startswith("    tried(")]


@pytest.fixture
async def files() -> Files:
    return await example_store()


async def show(files: Files, must_show: str, paths: list[str]) -> tuple[CheckResult, set[str]]:
    """Opens the pages, and returns which catalog addresses the store asked for."""
    asked: set[str] = set()

    async def read(_: Any, path: Any) -> tuple[int, str, bytes]:
        asked.add(str(path))
        answers = {
            "/storefront/v1/stores/example/products": [PRODUCT],
            "/storefront/v1/stores/example/products/tall-candle": PRODUCT,
        }
        found = answers.get(str(path))
        return 200 if found else 404, "application/json", json.dumps(found or {}).encode()

    return await open_pages(SANDBOXES, files, "example", read, paths, must_show), asked


async def test_the_standard_store_shows_the_notice_on_every_page(files: Files) -> None:
    settings = json.loads(files["store.config.json"])
    paths = ["/", "/products", "/products/tall-candle", "/about", "/cart", "/checkout"]
    paths += [f"/collections/{one['slug']}" for one in settings["collections"][:1]]
    result, asked = await show(files, TEST_NOTICE, paths)
    assert result.passed, result
    assert asked == {
        "/storefront/v1/stores/example/products",
        "/storefront/v1/stores/example/products/tall-candle",
    }


async def test_shown_code_cannot_get_out(files: Files) -> None:
    assert code_problems({FOOTER: ATTACK})  # it would never get this far
    report = "Report " + " ".join(f"{name}:blocked" for name in NAMES)
    result, _ = await show({**files, FOOTER: ATTACK.encode()}, report, ["/"])
    assert len(NAMES) == 13 and result.passed, result


async def test_a_page_that_fails_is_noticed(files: Files) -> None:
    """The build passes, because it does not run the pages."""
    broken = b"export function Footer() {\n  const x = [] as string[];\n  return x[0]!.length;\n}\n"
    result, _ = await show({**files, FOOTER: broken}, TEST_NOTICE, ["/"])
    assert not result.passed and "The page / failed" in result.problems[0], result
