import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

const SOURCE = join(import.meta.dirname, "..", "src");
const TOKENS = join(SOURCE, "app", "tokens.css");
const COLOR = /#[0-9a-f]{3,8}\b|\b(?:rgb|hsl|oklch|lab|lch|hwb)a?\(|\b(?:white|black)\b(?=\s*[;,)])/gi;

/** Without comments, because they are not used. */
const read = (path: string) => readFileSync(path, "utf8").replace(/\/\*[\s\S]*?\*\/|^\s*\/\/.*$/gm, "");
const tokens = new Map(
  [...read(TOKENS).matchAll(/--([\w-]+):\s*(?:light-dark\((#\w{6}),\s*(#\w{6})\)|(#\w{6}));/g)].map(
    ([, name, light, dark, both]) => [name!, [light ?? both!, dark ?? both!] as const],
  ),
);

test("colors are only in the list", () => {
  const files = readdirSync(SOURCE, { recursive: true, encoding: "utf8" });
  for (const file of files.filter((name) => /\.(css|tsx?)$/.test(name))) {
    const path = join(SOURCE, file);
    if (path === TOKENS) continue;
    // A store's own brand is data, and an address like "#top" is no color.
    const found = read(path).match(COLOR) ?? [];
    assert.deepEqual(found, [], `${file} has colors of its own`);
  }
});

test("every name that is used exists", () => {
  const names = new Set([...read(TOKENS).matchAll(/--([\w-]+):/g)].map(([, name]) => name!));
  for (const own of ["font-display", "font-text"]) names.add(own); // from layout.tsx
  const used = [...read(join(SOURCE, "app", "globals.css")).matchAll(/var\(--([\w-]+)/g)];
  assert.deepEqual([...new Set(used.map(([, name]) => name!))].filter((name) => !names.has(name)), []);
});

function brightness(color: string): number {
  const [r, g, b] = [1, 3, 5].map((at) => {
    const part = parseInt(color.slice(at, at + 2), 16) / 255;
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(one: string, other: string): number {
  const [dark, light] = [brightness(one), brightness(other)].sort((a, b) => a - b) as [number, number];
  return (light + 0.05) / (dark + 0.05);
}

const SURFACES = ["canvas", "sidebar", "surface", "subtle"];
const READ: [string, string[]][] = [
  ...["ink", "second", "body", "muted", "link"].map((name): [string, string[]] => [name, SURFACES]),
  ["bad", ["surface", "canvas", "bad-surface"]],
  ["warn", ["surface", "warn-surface"]],
  ["ink", ["tint", "bad-surface", "warn-surface"]],
  ["second", ["tint"]],
  ["link", ["tint"]],
  ["on-accent", ["accent-a", "accent-b", "accent-c", "deep-a", "deep-b", "deep-c"]],
];

for (const [mode, index] of [["light", 0], ["dark", 1]] as const) {
  const color = (name: string) => tokens.get(name)?.[index] ?? assert.fail(`${name} is missing`);

  test(`text can be read in ${mode}`, () => {
    for (const [text, places] of READ)
      for (const place of places) {
        const found = contrast(color(text), color(place));
        assert.ok(found >= 4.5, `${text} on ${place} is only ${found.toFixed(2)}`);
      }
  });

  test(`fields and the focus can be seen in ${mode}`, () => {
    for (const [name, place] of [["field", "surface"], ["focus", "surface"], ["focus", "canvas"]] as const) {
      const found = contrast(color(name), color(place));
      assert.ok(found >= 3, `${name} on ${place} is only ${found.toFixed(2)}`);
    }
  });
}
