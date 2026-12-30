"""Hostile code in a file that a store may change, run in a real sandbox (AX-10, NFR-004).

The code rules refuse all of this before it is ever built. These tests skip the rules on purpose:
the sandbox has to hold without them. Build the image first, as the README says.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from store_builder.agents.schemas import REAL_NOTICES, TEST_NOTICE, TEST_NOTICES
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
SELLING = {
    "delivery_from_minor": 150,
    "delivery_to_minor": 150,
    "areas": 1,
    "collect": True,
    "ways_to_pay": ["EVC Plus", "cash"],
    "return_days": 14,
    "currency": "USD",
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
OLDER_FOLDER = Path(__file__).parents[1] / "fakes" / "older_design"
OLDER = {
    f"src/{path.relative_to(OLDER_FOLDER).as_posix()}": path.read_bytes().replace(b"\r\n", b"\n")
    for path in OLDER_FOLDER.rglob("*.tsx")
}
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
            "/storefront/v1/stores/example/selling": SELLING,
        }
        found = answers.get(str(path))
        return 200 if found else 404, "application/json", json.dumps(found or {}).encode()

    return await open_pages(SANDBOXES, files, "example", read, paths, must_show), asked


async def test_the_standard_store_shows_the_notice_on_every_page(files: Files) -> None:
    settings = json.loads(files["store.config.json"])
    paths = ["/", "/products", "/products/tall-candle", "/about", "/cart", "/checkout"]
    paths += ["/search", "/search/candle", "/search/zzzz"]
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


async def test_older_designs_still_work(files: Files) -> None:
    """Parts that AI rewrote before there was a search, a gallery, or a language (NFR-408)."""
    assert len(OLDER) == 7 and all(path in files for path in OLDER)
    settings = json.loads(files["store.config.json"])
    settings |= {"language": "so"}
    settings["pages"]["notices"] = [TEST_NOTICES["so"]]
    config = {"store.config.json": json.dumps(settings).encode()}
    paths = ["/", "/products", "/products/tall-candle", "/cart", "/search", "/search/slim%20candle"]
    result, _ = await show({**files, **OLDER, **config}, TEST_NOTICES["so"], paths)
    assert result.passed, result


async def test_a_store_in_somali_finds_products(files: Files) -> None:
    settings = json.loads(files["store.config.json"]) | {"language": "so"}
    config = {"store.config.json": json.dumps(settings).encode()}
    for path, shown in (
        ("/search/slim%20candle", "alaab oo “slim candle” ah"),
        ("/search/50%25%20off%3F", "Wax lagama helin “50% off?”"),
    ):
        result, _ = await show({**files, **config}, shown, [path])
        assert result.passed, result


async def test_a_real_store_says_what_buying_means(files: Files) -> None:
    """The box on a product's page comes from Store Builder, and a design cannot change it."""
    settings = json.loads(files["store.config.json"]) | {"real": True}
    settings["pages"]["notices"] = [REAL_NOTICES["en"]]
    config = {"store.config.json": json.dumps(settings).encode()}
    box = (
        "<span>Delivery from $1.50, or collect it for free</span>"
        "<span>Pay with EVC Plus, cash on delivery</span><span>Return it within 14 days</span>"
    )
    for shown in (box, ' data-real="yes"'):  # the second one tells our own line what it is
        result, asked = await show({**files, **config}, shown, ["/products/tall-candle"])
        assert result.passed, (shown, result)
        assert "/storefront/v1/stores/example/selling" in asked
