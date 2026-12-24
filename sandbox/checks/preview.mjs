// Builds one store and shows it. Pages are asked for through stdin. The store reads its catalog
// from a small server in here, which passes each request on to Store Builder.

import http from "node:http";
import { listen, run, send, start, unpack } from "./box.mjs";

const STORE_PORT = 3000;
const CATALOG_PORT = 4000;
const MOST_BYTES = 10_000_000;
const waiting = new Map(); // catalog requests, by number
let last = 0;

const catalog = http.createServer((request, response) => {
  const id = ++last;
  waiting.set(id, response);
  response.on("close", () => waiting.delete(id));
  send({ catalog: id, method: request.method, path: request.url });
});

function answerCatalog({ catalog: id, status, type, body }) {
  const response = waiting.get(id);
  response?.writeHead(status, { "content-type": type });
  response?.end(Buffer.from(body, "base64"));
}

function readPage({ page: id, method, path, headers }) {
  const fail = () => send({ page: id, status: 502, headers: {}, body: "" });
  const options = { host: "127.0.0.1", port: STORE_PORT, method, path, headers, timeout: 20_000 };
  const request = http.request(options, (answer) => {
    const parts = [];
    let size = 0;
    answer.on("data", (part) => {
      size += part.length;
      if (size > MOST_BYTES) return request.destroy(new Error("too large"));
      parts.push(part);
    });
    answer.on("error", fail);
    answer.on("end", () => {
      const body = Buffer.concat(parts).toString("base64");
      send({ page: id, status: answer.statusCode, headers: answer.headers, body });
    });
  });
  request.on("timeout", () => request.destroy(new Error("too slow")));
  request.on("error", fail);
  request.end();
}

async function open({ files, store }) {
  const problem = unpack(files);
  if (problem) return send({ problem });
  const built = await run("next", ["build"]);
  if (!built.ok) return send({ problem: "build", output: built.output });
  await new Promise((resolve) => catalog.listen(CATALOG_PORT, "127.0.0.1", resolve));
  const server = start("next", ["start", "--hostname", "127.0.0.1", "--port", `${STORE_PORT}`], {
    STORE_API_URL: `http://127.0.0.1:${CATALOG_PORT}`,
    STORE_PUBLIC_ID: store,
  });
  server.stderr.resume();
  server.on("close", () => process.exit(1));
  let ready = false;
  server.stdout.on("data", (part) => {
    if (ready || !String(part).includes("Ready")) return;
    ready = true;
    send({ ready: true });
  });
}

listen((message) => {
  if (message.files) return open(message);
  if (message.catalog) return answerCatalog(message);
  readPage(message);
});
