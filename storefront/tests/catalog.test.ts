/** Filtering, sorting, and choosing. Run with: npm test */

import assert from "node:assert/strict";
import { test } from "node:test";
import { browse, canChoose, chosenSort, findVariant, inCollection } from "../src/lib/catalog.ts";
import { isAvailable, pick, picturesOf, price, priceLabel, similar, type Product } from "../src/lib/catalog.ts";
import type { Filter } from "../src/lib/config.ts";

const base = { description: "", currency: "USD", attributes: [], options: [], variants: [] };
const image = { kind: "placeholder", ref: "general", alt: "" } as const;
const version = (size: string, color: string, price_minor: number, open = true) => ({
  id: `${size}-${color}`,
  choices: { Size: size, Color: color },
  price_minor,
  availability: open ? ("available" as const) : ("unavailable" as const),
});
const shirt: Product = {
  ...base,
  id: "1",
  slug: "shirt",
  name: "Shirt",
  category: "Tops",
  price_minor: 2000,
  image,
  availability: "available",
  options: [
    { name: "Size", values: ["S", "M"] },
    { name: "Color", values: ["Red", "Blue"] },
  ],
  variants: [version("S", "Red", 2000), version("M", "Blue", 2500), version("M", "Red", 100, false)],
};
const tote: Product = {
  ...base,
  id: "2",
  slug: "tote",
  name: "Bag",
  category: "Bags",
  price_minor: 1250,
  image,
  availability: "available",
};
const all = [shirt, tote];
const filters: Filter[] = [
  { kind: "category", name: null },
  { kind: "price", name: null },
  { kind: "option", name: "Size" },
  { kind: "option", name: "Color" },
];
const names = (query: Record<string, string | string[]>) =>
  browse(all, filters, query, "featured").map((product) => product.name);

test("prices are shown from whole cents", () => {
  assert.equal(price(1250, "USD"), "$12.50");
  assert.equal(price(2000, "USD"), "$20");
  assert.equal(priceLabel(shirt), "From $20"); // the cheaper version is not available
});

test("filters combine, and one version must fit all of them", () => {
  assert.deepEqual(names({}), ["Shirt", "Bag"]);
  assert.deepEqual(names({ category: ["Tops", "Bags"] }), ["Shirt", "Bag"]);
  assert.deepEqual(names({ "option:Size": "M", "option:Color": "Blue" }), ["Shirt"]);
  assert.deepEqual(names({ "option:Size": "S", "option:Color": "Blue" }), []);
  assert.deepEqual(names({ "option:Size": "M", "option:Color": "Red" }), []); // not available
  assert.deepEqual(names({ "option:Color": "Blue", max: "22" }), []);
  assert.deepEqual(names({ max: "15" }), ["Bag"]);
  assert.deepEqual(names({ min: "24", max: "26" }), ["Shirt"]);
  assert.deepEqual(names({ min: "nonsense" }), ["Shirt", "Bag"]);
});

test("sorting ignores an unknown order", () => {
  assert.equal(chosenSort({ sort: "constructor" }, "name"), "name");
  const sorted = (sort: "price_low" | "name" | "newest") => browse(all, [], {}, sort)[0]?.name;
  assert.deepEqual([sorted("price_low"), sorted("name"), sorted("newest")], ["Bag", "Bag", "Bag"]);
  assert.deepEqual(all, [shirt, tote]);
});

test("a choice leads to one version", () => {
  assert.equal(findVariant(shirt, { Size: "M" }), undefined);
  assert.equal(findVariant(shirt, { Size: "M", Color: "Blue" })?.price_minor, 2500);
  assert.equal(findVariant(shirt, { Size: "S", Color: "Blue" }), undefined);
  assert.equal(canChoose(shirt, { Size: "S" }, "Color", "Blue"), false);
  assert.equal(canChoose(shirt, { Size: "S" }, "Color", "Red"), true);
  const gone = { ...shirt, variants: shirt.variants.slice(2) };
  assert.equal(isAvailable(gone), false);
});

test("collections hold a category or chosen products, and removed ones disappear", () => {
  const collection = { slug: "x", name: "X", intro: "", category: "Bags", product_ids: ["1"] };
  assert.equal(inCollection(collection, all).length, 2);
  assert.deepEqual(pick(["2", "gone"], all), [tote]);
});

test("other products come from the same collection or category, and can be bought", () => {
  const make = (id: string, category: string, open = true): Product => ({
    ...tote,
    id,
    category,
    availability: open ? "available" : "unavailable",
  });
  const own = make("own", "Bags");
  const products = [own, make("a", "Bags"), make("b", "Bags", false), make("c", "Tops"), make("d", "Hats")];
  const gifts = { slug: "gifts", name: "Gifts", intro: "", category: null, product_ids: ["c", "own"] };
  const ids = (collections: (typeof gifts)[]) => similar(own, products, collections).map((one) => one.id);
  assert.deepEqual(ids([gifts]), ["c", "a"]);
  assert.deepEqual(ids([]), ["a"]);
  const many = Array.from({ length: 9 }, (_, index) => make(`${index}`, "Bags"));
  assert.equal(similar(own, many, []).length, 4);
});

test("a product shows each picture once, and a drawing alone", () => {
  const photo = (ref: string) => ({ kind: "image", ref, alt: "" }) as const;
  const refs = (product: Product) => picturesOf(product).map((one) => one.ref);
  assert.deepEqual(refs(tote), ["general"]);
  assert.deepEqual(refs({ ...tote, pictures: [photo("x")] }), ["general"]);
  assert.deepEqual(refs({ ...tote, image: photo("a"), pictures: [photo("b"), photo("a")] }), ["a", "b"]);
});
