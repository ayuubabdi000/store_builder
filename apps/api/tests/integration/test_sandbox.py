"""Real sandboxes. Build the image first, as the README says (NFR-004, NFR-005, FR-028)."""

import asyncio
import json
import subprocess
from pathlib import Path

import pytest

from store_builder.commerce.versions import CONFIG_FILE, Files, build_source, latest_commit
from store_builder.sandbox.checks import check_store, passed
from store_builder.sandbox.provider import DockerSandbox, SandboxUnavailable

SANDBOXES = DockerSandbox("store-builder-sandbox:dev")
EXAMPLE = Path(__file__).resolve().parents[4] / "storefront" / CONFIG_FILE
# Runs while the store is built, and reports through an error message.
ATTACK = """
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { lookup } from "node:dns/promises";
const tried = async (name: string, work: () => unknown) => {
  try { await work(); return `${name}:ESCAPED`; } catch { return `${name}:blocked`; }
};
const reach = (address: string) => fetch(address, { signal: AbortSignal.timeout(2000) });
export default async () => {
  const found = await Promise.all([
    tried("internet", () => reach("http://1.1.1.1")),
    tried("host", () => reach("http://host.docker.internal:27018")),
    tried("cloud", () => reach("http://169.254.169.254/latest/meta-data")),
    tried("names", () => lookup("example.com")),
    tried("change-image", () => writeFileSync("/app/checks/check.mjs", "")),
    tried("change-packages", () => writeFileSync("/app/node_modules/next/x", "")),
    tried("system-files", () => writeFileSync("/etc/x", "")),
    tried("passwords", () => readFileSync("/etc/shadow")),
    tried("docker", () => { if (!existsSync("/var/run/docker.sock")) throw 0; }),
    tried("root", () => { if (process.getuid!() !== 0) throw 0; }),
    tried("powers", () => {
      if (/CapEff:\\s+0+\\n/.test(readFileSync("/proc/self/status", "utf8"))) throw 0;
    }),
    tried("secrets", () => {
      if (!/MONGO|TOKEN|SECRET|STORE_/.test(readFileSync("/proc/1/environ", "utf8"))) throw 0;
    }),
  ]);
  throw new Error("error report " + found.join(" "));
};
"""


@pytest.fixture
async def files() -> Files:
    return await build_source(await latest_commit(), json.loads(EXAMPLE.read_text("utf-8")))


def left_behind() -> str:
    listing = ["docker", "ps", "--all", "--quiet", "--filter", "name=store-builder-check-"]
    return subprocess.run(listing, capture_output=True, text=True, check=True).stdout  # noqa: S603


async def test_a_good_store_passes_and_problems_can_be_read(files: Files) -> None:
    bad_type = {**files, "src/sections/Extra.tsx": b'export const size: number = "big";\n'}
    bad_import = {
        **files,
        "src/sections/About.tsx": files["src/sections/About.tsx"]
        + b'\n// @ts-ignore\nimport "./missing-file";\n',
    }
    good, wrong, broken = await asyncio.gather(
        *(check_store(SANDBOXES, source) for source in (files, bad_type, bad_import))
    )
    assert passed(good), good
    assert [r.name for r in wrong] == ["types"] and not passed(wrong)
    assert wrong[0].problems == [
        "src/sections/Extra.tsx, line 1: Type 'string' is not assignable to type 'number'."
    ]
    assert not passed(broken) and broken[-1].name == "build"
    assert "missing-file" in " ".join(broken[-1].problems), broken
    assert "/app/work" not in " ".join(broken[-1].problems)
    assert not left_behind()


async def test_a_store_cannot_get_out(files: Files) -> None:
    [result] = await check_store(SANDBOXES, {**files, "next.config.ts": ATTACK.encode()})
    report = " ".join(result.problems)
    assert report.count(":blocked") == 12, report
    assert "ESCAPED" not in report


async def test_a_slow_or_stopped_check_leaves_nothing(files: Files) -> None:
    endless = {**files, "next.config.ts": b"while (true) {}\nexport default {};\n"}
    [slow] = await check_store(SANDBOXES, endless, longest=4)
    assert slow.problems == ["It took longer than 4 seconds."]
    work = asyncio.create_task(check_store(SANDBOXES, endless))
    await asyncio.sleep(2)
    work.cancel()
    with pytest.raises(asyncio.CancelledError):
        await work
    assert not left_behind()


async def test_the_image_must_exist_and_fit(files: Files) -> None:
    with pytest.raises(SandboxUnavailable):
        await check_store(DockerSandbox("store-builder-sandbox:missing"), files)
    with pytest.raises(SandboxUnavailable, match="older"):
        await check_store(SANDBOXES, {**files, "package-lock.json": b"{}"})
