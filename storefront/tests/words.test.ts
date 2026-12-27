/** Every fixed word exists in both languages, and none is written into a page. */

import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { WORDS } from "../src/lib/words.ts";

const said = (value: unknown): string =>
  typeof value === "function" ? String(value.length === 2 ? value(3, "x") : value(["x"])) : String(value);

test("no word is missing or was forgotten in English", () => {
  for (const [key, english] of Object.entries(WORDS.en)) {
    if (key === "problems" || key === "sorts") continue;
    const somali = WORDS.so[key as keyof typeof WORDS.so];
    assert.ok(said(somali).trim(), key);
    if (typeof english === "string") assert.notEqual(somali, english, key);
  }
  assert.deepEqual(Object.keys(WORDS.so.sorts), Object.keys(WORDS.en.sorts));
});

test("no page or component has words of its own", () => {
  const found: string[] = [];
  for (const folder of ["app", "components", "sections"])
    for (const file of readdirSync(`src/${folder}`, { recursive: true, encoding: "utf8" })) {
      if (!file.endsWith(".tsx")) continue;
      const code = readFileSync(`src/${folder}/${file}`, "utf8")
        .replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "")
        .replace(/=>|[<>]=/g, "");
      // Text between two tags, and labels that are read aloud.
      for (const [, text] of code.matchAll(/>\s*([A-Z][a-z]+[^<>{}=;()]*)</g)) found.push(`${file}: ${text!.trim()}`);
      for (const [, text] of code.matchAll(/(?:aria-label|title|placeholder|alt)="([^"]+)"/g)) found.push(`${file}: ${text}`);
    }
  assert.deepEqual(found, []);
});
