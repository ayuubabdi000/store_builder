/** The price on each AI button, and what becomes of it (008, Stories 1 and 3). */

import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { settings } from "./playwright.config";
import { answer, approveAll, openStep, sayWho, submitBrief } from "./steps";

const credits = (...what: string[]) =>
  execFileSync("uv", ["run", "--directory", "../../apps/api", "python", "-m", "tests.credits_on", ...what], {
    env: { ...process.env, ...settings },
  });

test.beforeEach(() => void problems.splice(0));
test.afterAll(() => void credits("off"));

test("an owner sees each price before pressing, and every change afterwards", async ({ page }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await submitBrief(page);
  // Before credits begin, no button has a price.
  await expect(page.getByRole("button", { name: "Create my business plan" })).toHaveText("Create my business plan");
  credits("on", "30");
  await page.reload();
  const plan = page.getByRole("button", { name: "Create my business plan" });
  await expect(plan).toContainText("15 credits, 30 left");
  await check(page, "credits-plan");
  await plan.click();
  await answer(page);
  await page.getByRole("button", { name: "Confirm this plan" }).click();
  await expect(page.getByRole("heading", { name: "Name and words" })).toBeVisible();

  const brand = page.getByRole("button", { name: "Suggest a new brand" });
  await expect(brand).toContainText("3 credits, 15 left");
  await check(page, "credits-brand");
  await brand.click();
  await expect(brand).toContainText("3 credits, 12 left");

  // The price changes while the page is open: nothing begins before the owner has seen the new one.
  credits("price", "create_brand", "4");
  await brand.click();
  await expect(page.getByText("This costs something else now. Nothing was started.")).toBeVisible();
  await expect(brand).toContainText("4 credits, 12 left");
  await brand.click();
  await expect(brand).toContainText("4 credits, 8 left");

  await openStep(page, "Products");
  await expect(page.getByRole("button", { name: "Suggest other products" })).toContainText("12 credits, 8 left");
  await page.getByRole("button", { name: "Suggest other products" }).click();
  await expect(page.getByText("This costs 12 credits, and you have 8.")).toBeVisible();
  await expect(page.getByText("4 more are needed.")).toBeVisible();
  await check(page, "credits-too-few");

  await openStep(page, "Pictures");
  await expect(page.getByRole("button", { name: "Create all missing pictures" })).toContainText(/\d+ credits, 8 left/);
  await page.getByRole("button", { name: "Open Main picture" }).click();
  await page.getByRole("button", { name: "Create a new picture" }).click();
  await expect(page.getByRole("button", { name: "Change this picture" })).toContainText("1 credit, 7 left");
  await check(page, "credits-picture");

  // The note, and the list.
  await expect(page.getByText("7 credits are left this month.")).toBeVisible();
  await page.goto("/account");
  await page.getByRole("main").getByRole("link", { name: "See your credits" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Your credits" })).toBeVisible();
  const changes = page.getByRole("region", { name: "All changes" });
  await expect(changes.getByRole("listitem")).toHaveCount(5);
  await expect(changes.getByRole("listitem").first()).toContainText("−1 AI work: A new picture");
  await expect(changes.getByRole("listitem").first()).toContainText("in Candle shop, charged, 7 left");
  await expect(changes.getByRole("listitem").last()).toContainText("+30 New month");
  await check(page, "credits-list");
  await page.context().addCookies([{ name: "language", value: "so", url: "http://localhost:3100" }]);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Dhibcahaaga" })).toBeVisible();
  await check(page, "credits-list-so");
  expect(problems).toEqual([]);
});

test("without a plan, everything by hand works, and the rest leads to the plans", async ({ page }) => {
  test.setTimeout(420_000);
  page.setDefaultTimeout(15_000);
  // A store from before, which is ready to be published.
  credits("off");
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  await page.getByRole("button", { name: "Create my store" }).click();
  await page.getByRole("main").getByRole("link", { name: "Publish" }).click({ timeout: 150_000 });
  await sayWho(page);
  credits("day");
  await page.reload();
  const publish = page.getByRole("button", { name: "Publish this version" });
  await expect(publish).toContainText("needs a plan");
  await check(page, "no-plan-publish");
  await publish.click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByText("This needs a plan that is paid.")).toBeVisible();
  await page.getByRole("link", { name: "See the plans" }).click();
  await expect(page.getByText("You have no plan. You can prepare your store and add products by hand.")).toBeVisible();
  await check(page, "no-plan");

  // Somebody new.
  await page.context().clearCookies();
  await submitBrief(page);
  const plan = page.getByRole("button", { name: "Create my business plan" });
  await expect(plan).toContainText("15 credits, needs a plan");
  await plan.click();
  await expect(page.getByRole("link", { name: "See the plans" })).toBeVisible();
  await check(page, "no-plan-button");
  await openStep(page, "Products");
  await expect(page.getByText("to let the AI find products. You can add your own now.")).toBeVisible();
  await page.getByRole("button", { name: "Add a product" }).click();
  await page.getByLabel("Name", { exact: true }).fill("My own candle");
  await page.getByLabel("Description").fill("Made at home.");
  await page.getByLabel("Price (USD)").fill("12");
  await page.getByRole("button", { name: "Save product" }).click();
  await expect(page.locator(".product", { hasText: "My own candle" })).toBeVisible();
  await check(page, "no-plan-products");
  expect(problems).toEqual([]);
});
