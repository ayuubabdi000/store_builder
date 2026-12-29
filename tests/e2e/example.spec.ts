/** Somebody without an account looks at the example before paying, and cannot order there (008, Story 7). */

import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { settings } from "./playwright.config";
import { approveAll, sayWho } from "./steps";

const BUILDING = 200_000;
const credits = (...what: string[]) =>
  execFileSync("uv", ["run", "--directory", "../../apps/api", "python", "-m", "tests.credits_on", ...what], {
    env: { ...process.env, ...settings },
  });

test.beforeEach(() => void problems.splice(0));
test.afterAll(() => void credits("off"));

test("the example shows everything, and asks for nothing", async ({ page, browser }) => {
  test.setTimeout(600_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.getByRole("main").getByRole("button", { name: "Publish" })).toBeVisible({ timeout: BUILDING });
  await page.goto(`${page.url().replace(/\/preview$/, "")}/deploy`);
  await sayWho(page);
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: BUILDING });
  credits("example");

  const somebody = await (await browser.newContext()).newPage();
  somebody.setDefaultTimeout(15_000);
  await somebody.goto("http://localhost:3100/prices");
  await expect(somebody.getByText("Hand-poured candles made from beeswax.")).toBeVisible();
  await check(somebody, "prices-with-example");
  const address = (await somebody.getByRole("link", { name: /^Open the example/ }).getAttribute("href"))!;
  await somebody.goto(`${address}/products`);
  await somebody.getByRole("link", { name: "Morning candle" }).click();
  await somebody.getByRole("button", { name: "Add to cart" }).click();
  await expect(somebody.getByText("Added to your cart.")).toBeVisible();
  await somebody.getByRole("link", { name: "View cart" }).click();
  // This version of the store was made for test orders, and would ask for a name.
  await somebody.getByRole("link", { name: "Go to checkout" }).click();
  await expect(somebody.getByRole("heading", { name: "This store is an example" })).toBeVisible();
  await expect(somebody.locator("input, textarea, select")).toHaveCount(0);
  await check(somebody, "example-order");
  await somebody.getByRole("link", { name: "What Store Builder costs" }).click();
  await expect(somebody).toHaveURL("http://localhost:3100/prices");
  await page.goto(`${store}/orders`);
  await expect(page.getByText("There are no orders yet.")).toBeVisible();
  expect(problems).toEqual([]);
});
