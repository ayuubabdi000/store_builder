"""Builds the example store in a sandbox, opens it like a published one, and tries to break out.

Run it on every new server, and after changing its container runtime:
python -m store_builder.sandbox.selftest
"""

import asyncio
import json
import time

from store_builder.commerce.versions import CONFIG_FILE, Files, build_source, latest_commit, source
from store_builder.core.config import get_settings
from store_builder.sandbox.checks import check_store, pack, passed
from store_builder.sandbox.provider import SandboxProvider, open_sandboxes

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
TRIES = ATTACK.count(" tried(")


async def example_store() -> Files:
    commit = await latest_commit()
    return await build_source(commit, json.loads((await source(commit))[CONFIG_FILE]))


async def try_to_escape(sandboxes: SandboxProvider, files: Files) -> tuple[bool, str]:
    """Whether every try was blocked, and what the store reported."""
    [result] = await check_store(sandboxes, {**files, "next.config.ts": ATTACK.encode()})
    report = " ".join(result.problems)
    return report.count(":blocked") == TRIES and "ESCAPED" not in report, report


async def try_to_publish(sandboxes: SandboxProvider, files: Files) -> tuple[bool, str]:
    """Whether a published store starts within its smaller share of memory."""
    started = time.monotonic()
    async with asyncio.timeout(180), sandboxes.open("shop") as box:
        await box.send({"files": pack(files), "store": "example"})
        message = await box.receive() or {}
    if message.get("ready") is True:
        return True, f"passed in {time.monotonic() - started:.1f} s"
    return False, f"FAILED: {str(message)[-500:]}"


async def main() -> None:
    sandboxes = open_sandboxes(get_settings())
    files = await example_store()
    results = await check_store(sandboxes, files)
    for result in results:
        print(f"{result.name}: {'passed' if result.passed else 'FAILED'} in {result.seconds} s")
        print(*result.problems, sep="\n", end="\n" if result.problems else "")
    opened, how = await try_to_publish(sandboxes, files)
    print(f"published store: {how}")
    blocked, report = await try_to_escape(sandboxes, files)
    print(f"escape attempts: {'all blocked' if blocked else 'NOT ALL BLOCKED: ' + report}")
    if not (passed(results) and opened and blocked):
        raise SystemExit("This server is not ready for stores yet.")
    print("This server can build stores safely.")


if __name__ == "__main__":
    asyncio.run(main())
