// Shared by both programs that run inside the sandbox. The sandbox has no network, so everything
// arrives as lines on stdin and leaves as lines on stdout. Each line is one JSON message.

import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, sep } from "node:path";
import { createInterface } from "node:readline";

export const WORK = "/app/work";
const FIXED = new Set(["package.json", "package-lock.json"]); // decided by the image
const MOST_OUTPUT = 20_000;

export const send = (message) => process.stdout.write(`${JSON.stringify(message)}\n`);

/** Calls `handle` for each message. Ends the sandbox when Store Builder goes away. */
export function listen(handle) {
  const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
  lines.on("line", (line) => handle(JSON.parse(line)));
  lines.on("close", () => process.exit(0));
}

/** Writes the store's source. Returns the problem, if this image does not fit it. */
export function unpack(files) {
  const lock = createHash("sha256").update(Buffer.from(files["package-lock.json"], "base64"));
  const own = createHash("sha256").update(readFileSync("/app/package-lock.json"));
  if (lock.digest("hex") !== own.digest("hex")) return "outdated";
  for (const [path, content] of Object.entries(files)) {
    const target = join(WORK, path);
    if (!target.startsWith(WORK + sep)) throw new Error("a file is outside the work folder");
    if (FIXED.has(path)) continue;
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, Buffer.from(content, "base64"));
  }
  return null;
}

const environment = {
  PATH: process.env.PATH,
  HOME: "/tmp",
  NODE_ENV: "production",
  NEXT_ROOT: "/app", // where the packages are
  NEXT_TELEMETRY_DISABLED: "1",
  NO_COLOR: "1",
};

export const start = (tool, args, extra = {}) =>
  spawn(`/app/node_modules/.bin/${tool}`, args, {
    cwd: WORK,
    env: { ...environment, ...extra },
    stdio: ["ignore", "pipe", "pipe"], // it never reaches the messages
  });

/** Runs one tool to its end. Only the last part of a very long output is kept. */
export function run(tool, args) {
  return new Promise((resolve) => {
    let output = "";
    const child = start(tool, args);
    for (const stream of [child.stdout, child.stderr])
      stream.on("data", (part) => (output = (output + part).slice(-MOST_OUTPUT)));
    child.on("error", (error) => resolve({ ok: false, output: String(error) }));
    child.on("close", (code) => resolve({ ok: code === 0, output }));
  });
}
