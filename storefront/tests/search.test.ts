/** Finding products by words. Run with: npm test */

import assert from "node:assert/strict";
import { test } from "node:test";
import type { Product } from "../src/lib/catalog.ts";
import { readWords, search, searchAddress } from "../src/lib/search.ts";

const make = (name: string, more: Partial<Product> = {}): Product => ({
  id: name,
  slug: name.toLowerCase().replaceAll(" ", "-"),
  name,
  description: "",
  price_minor: 100,
  currency: "USD",
  category: "Things",
  image: { kind: "placeholder", ref: "general", alt: "" },
  attributes: [],
  options: [],
  variants: [],
  availability: "available",
  ...more,
});
const all = [
  make("Wax wraps", { description: "Made with honey from the hills." }),
  make("Raw HONEYCOMB", { category: "Food" }),
  make("Café mug", { attributes: [{ name: "Material", value: "Clay" }] }),
  make("Candle", { category: "Honey", options: [{ name: "Color", values: ["Red"] }] }),
  make("Honey"),
];
const names = (words: string) => search(all, words).map((one) => one.name);

test("the name counts most, then category, details, and description", () => {
  assert.deepEqual(names("honey"), ["Honey", "Raw HONEYCOMB", "Candle", "Wax wraps"]);
});

test("capital letters, accents, and the end of a word do not matter", () => {
  assert.deepEqual(names("CAFE"), ["Café mug"]);
  assert.deepEqual(names("café"), ["Café mug"]);
  assert.deepEqual(names("cla"), ["Café mug"]);
  assert.deepEqual(names("comb"), []); // only the beginning of a word counts
});

test("every word has to be there", () => {
  assert.deepEqual(names("red candle"), ["Candle"]);
  assert.deepEqual(names("red honeycomb"), []);
  assert.deepEqual(names("  "), []);
  assert.deepEqual(names("zzzz"), []);
  assert.deepEqual(names("\"(<*"), []);
});

test("words survive the way through an address", () => {
  for (const words of ["honey candle", "50% off?", "a/b #1", "dambiisha “cad”"]) {
    const path = searchAddress(words);
    assert.match(path, /^\/search\/[^/?#\s]+$/);
    assert.equal(readWords(path.slice("/search/".length)), words);
  }
  assert.equal(readWords("%E0%A4%A"), "");
  assert.equal(readWords("x".repeat(500)).length, 80);
});
