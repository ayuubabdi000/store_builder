/** The page "Your plan" of an owner (006, FR-534). The whole way of a payment is in test_plans.py. */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";

test.beforeEach(() => void problems.splice(0));

test("without plans, Store Builder costs nothing and says so", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`plans-${crypto.randomUUID().slice(0, 8)}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: /^I have an idea/ })).toBeVisible();
  await page.goto("/account");
  await page.getByRole("link", { name: "See your plan" }).click();
  await expect(page.getByRole("heading", { name: "Your plan" })).toBeVisible();
  await expect(page.getByText("Store Builder costs you nothing now.")).toBeVisible();
  await expect(page.getByText("There is no plan to choose now.")).toBeVisible();
  await check(page, "your-plan");
  expect(problems).toEqual([]);
});
