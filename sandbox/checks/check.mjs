// Checks one store: are its types right, and does it build? Later checks need the earlier ones.

import { listen, run, send, unpack } from "./box.mjs";

const CHECKS = [
  ["types", ["next", ["typegen"]], ["tsc", ["--noEmit", "--incremental", "false"]]],
  ["build", ["next", ["build"]]],
];

listen(async ({ files }) => {
  const problem = unpack(files);
  if (problem) return send({ problem });
  for (const [check, ...tools] of CHECKS) {
    const started = Date.now();
    let result = { ok: true, output: "" };
    for (const [tool, args] of tools) if (result.ok) result = await run(tool, args);
    send({ check, ...result, seconds: Math.round((Date.now() - started) / 100) / 10 });
    if (!result.ok) break;
  }
  send({ done: true });
});
