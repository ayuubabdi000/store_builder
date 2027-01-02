import assert from "node:assert/strict";
import { test } from "node:test";
import { ADMIN, adminPages, isRunning, pagesFor, STEPS } from "../src/lib/steps.ts";

const pages = (list: { page: string }[]) => list.map((one) => one.page);
const orders = (state: string) => [{ id: "orders", state, count: null }] as never;

test("a published store has its products in the menu for running it, and only there", () => {
  assert.deepEqual(pages(adminPages(true)).slice(0, 5), ["overview", "orders", "products", "images", "customers"]);
  assert.deepEqual(pages(pagesFor(null, false, true)), ["brief", "generate", "brand", "preview", "edit", "deploy"]);
});

test("before publishing, both menus stay as they were", () => {
  assert.deepEqual(pagesFor(null, true, false), ADMIN);
  assert.deepEqual(pagesFor(null, false, false), STEPS);
});

test("an owner who sells already has four steps, and later the same menu for running the store", () => {
  assert.deepEqual(pages(pagesFor(null, false, false, true)).slice(0, 4), ["own/business", "own/products", "own/selling", "own/look"]);
  assert.ok(!pages(pagesFor(null, false, false, true)).includes("generate"));
  assert.deepEqual(pages(pagesFor(null, false, true, true)), ["own/business", "own/look", "edit", "deploy", "brief"]);
  assert.deepEqual(pagesFor(null, true, true, true), adminPages(true));
});

test("a helper sees each page once", () => {
  const helps = { orders: false, products: true } as never;
  for (const runs of [true, false]) assert.deepEqual(pages(pagesFor(helps, false, runs)), ["stock", "emails", "products", "images"]);
});

test("without an answer about the steps, nothing is said to be published", () => {
  assert.equal(isRunning(null), false);
  assert.equal(isRunning(orders("locked")), false);
  assert.equal(isRunning(orders("open")), true);
});
