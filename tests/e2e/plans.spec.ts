/** The page "Your plan" of an owner (006, FR-534). The whole way of a payment is in test_plans.py. */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";

test.beforeEach(() => void problems.splice(0));
test.afterAll(() => expect(problems).toEqual([]));

test("without plans, Store Builder costs nothing and says so", async ({ page }) => {
  await page.goto("/account");
  await page.getByRole("link", { name: "See your plan" }).click();
  await expect(page.getByRole("heading", { name: "Your plan" })).toBeVisible();
  await expect(page.getByText("Store Builder costs you nothing now.")).toBeVisible();
  await expect(page.getByText("There is no plan to choose now.")).toBeVisible();
  await check(page, "your-plan");
});
