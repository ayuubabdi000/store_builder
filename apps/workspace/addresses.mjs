// Runs before the website starts on a server. The finished website is made once and used for the test
// copy and the real one, so its two addresses are put in here, when it starts.
//
// It also makes new keys for a part of Next.js that we do not use. The finished website can be
// downloaded by everybody, so nobody may know them from there.

import { randomBytes } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";

const { API_URL, PREVIEW_ORIGIN } = process.env;
if (!API_URL || !PREVIEW_ORIGIN) throw new Error("Set API_URL and PREVIEW_ORIGIN.");
const previews = new URL(PREVIEW_ORIGIN);
const wanted = [
  ["http://api.invalid:8000", API_URL],
  ["https://*.preview.invalid", `${previews.protocol}//*.${previews.host}`],
];

const ROUTES = ".next/routes-manifest.json";
let routes = readFileSync(ROUTES, "utf8");
for (const [marker, address] of wanted) {
  routes = routes.replaceAll(marker, address);
  // Otherwise the website would open, but nothing in it would work.
  if (!routes.includes(address)) throw new Error(`This website was made for another address than ${address}.`);
}
writeFileSync(ROUTES, routes);

const PAGES = ".next/prerender-manifest.json";
const pages = JSON.parse(readFileSync(PAGES, "utf8"));
pages.preview = {
  previewModeId: randomBytes(16).toString("hex"),
  previewModeSigningKey: randomBytes(32).toString("hex"),
  previewModeEncryptionKey: randomBytes(32).toString("hex"),
};
writeFileSync(PAGES, JSON.stringify(pages));
