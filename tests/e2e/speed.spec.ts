/**
 * How fast a shopper can read the pages at 400 kilobits a second (NFR-404 and NFR-409 of specs/005). Too slow for
 * every run, so it runs only with a folder of photos: PHOTOS=<folder> npm run test:published -- speed.spec.ts
 */

import { createRequire } from "node:module";
import { test } from "@playwright/test";
import { allowRealOrders, openRealStore, shopAt } from "./real";

test("pages on a slow phone connection", async ({ page, browser }) => {
  test.skip(!process.env.PHOTOS, "needs a folder of photos");
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  const { address } = await openRealStore(page);
  allowRealOrders("photos", process.env.PHOTOS!);
  const { shopper, order } = await shopAt(browser, address);
  await order(/^EVC Plus/);
  const mine = shopper.url();
  await shopper.goto(`${address}/products`);
  await shopper.getByRole("link", { name: "Morning candle" }).click();
  await shopper.waitForURL(/\/products\/./);
  const { measure } = createRequire(__filename)("../evaluation/slow_pages.cjs");
  // The small pages first, which are the ones for paying.
  await measure(browser, [[mine], [`${address}/-/info`], [`${address}/`], [`${address}/products`], [shopper.url()]]);
});
