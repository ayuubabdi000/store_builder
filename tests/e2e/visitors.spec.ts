/** Counted visits of a published store reach the owner's Dashboard (specs/006-complete-product, Story 7). */

import { devices, expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { approveAll } from "./steps";

test.beforeEach(() => void problems.splice(0));

const BUILDING = 200_000;

test("an owner sees how many people came, and where they stopped", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Change contact…" }).click();
  await page.getByLabel("Your name, or the name of your business").fill("Amina");
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByRole("button", { name: "Change contact…" })).toBeVisible();
  await page.goto(`${store}/preview`);
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.locator('iframe[title="Your store"]')).toBeVisible({ timeout: BUILDING });
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: BUILDING });
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;

  // On the real server, our own web server names each visitor. Here the test does.
  const visit = async (from: string) => {
    const context = await browser.newContext({ ...devices["Pixel 7"], extraHTTPHeaders: { "X-Forwarded-For": from } });
    const one = await context.newPage();
    one.setDefaultTimeout(15_000);
    await one.goto(address);
    await expect(one.getByRole("link", { name: "Cart", exact: true })).toBeVisible();
    return one;
  };
  const only = await visit("41.223.1.1");
  await only.reload(); // twice on one day is one person
  const looks = await visit("41.223.1.2");
  await looks.goto(`${address}/products`);
  await looks.getByRole("link", { name: "Morning candle" }).click(); // inside the open store, without a new page
  await expect(looks.getByRole("heading", { level: 1, name: "Morning candle" })).toBeVisible();
  const buys = await visit("41.223.1.3");
  await buys.goto(`${address}/products`);
  await buys.getByRole("link", { name: "Morning candle" }).click();
  await buys.getByRole("button", { name: "Add to cart" }).click();
  await expect(buys.getByText("Added to your cart.")).toBeVisible();

  const card = page.getByRole("region", { name: "Visitors" });
  await expect(async () => {
    await page.goto(`${store}/overview`);
    await expect(card.getByText("3 people in the last 7 days.")).toBeVisible({ timeout: 3_000 });
  }).toPass({ timeout: 90_000, intervals: [10_000] }); // the sums are saved twice a minute
  const line = (name: string) => card.locator(".best li").filter({ hasText: name });
  await expect(line("Opened a product")).toContainText("2 people");
  await expect(line("Put something into the cart")).toContainText("1 person");
  await expect(line("Ordered")).toContainText("0 people");
  await expect(card.getByRole("listitem").filter({ hasText: "Morning candle" })).toContainText("2 people");
  await check(page, "Dashboard: visitors");
  expect(problems, problems.join("\n")).toEqual([]);
});
