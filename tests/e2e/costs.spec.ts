/** What a product really costs: the owner's numbers, a found product, and the question before a loss (specs/011-better-sourcing, Story 2). */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { asOperator } from "./operator";
import { confirmPlan } from "./steps";

test.beforeEach(() => void problems.splice(0));

test("an owner sees what they earn, and is asked before a loss", async ({ page }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await confirmPlan(page);
  const products = page.url().replace(/brand$/, "products");
  await page.goto(products);
  await expect(page.getByText(/^You earn at most .* Not known yet: shipping and customs$/).first()).toBeVisible();

  // Once for the whole store.
  await page.getByText("Shipping, customs, and what you want to keep").click();
  await page.getByLabel("Shipping for one kilo").fill("a lot");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Write the price for one kilo like 8.50")).toBeVisible();
  await page.getByLabel("Shipping for one kilo").fill("8");
  await page.getByLabel("Customs, in percent").fill("10");
  await page.getByLabel("What you want to keep of each price, in percent").fill("40");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Saved. All sums below are new.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Rates By Exchange Rate API" }).first()).toBeVisible();
  await check(page, "Products: shipping and customs");

  // An invented product: 4.19 at the supplier, and 206 grams.
  await page.goto(`${products}/search`);
  await page.getByLabel("What are you looking for?").fill("wooden spoon");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  const name = "Wooden spoon, compact";
  await expect(page.locator(".finds .product").filter({ hasText: name })).toContainText("4.19 USD");
  await page.getByRole("button", { name: `Add to my products ${name}` }).click();
  await expect(page.getByRole("button", { name: `Added ${name}` })).toBeDisabled();
  await page.goto(products);
  const spoon = page.locator(".product").filter({ has: page.getByRole("heading", { name }) });
  await expect(spoon.getByText(/^You earn [\d.]+ USD on each piece$/)).toBeVisible();
  await spoon.locator("details.more > summary").click();
  await spoon.getByRole("button", { name: `Costs of ${name}` }).click();
  const costs = spoon.getByRole("form", { name: `Costs of ${name}` });
  await expect(costs.getByText("The marketplace says 206 grams with packing.")).toBeVisible();
  // 206 grams at 8.00 are 1.65, and 10 percent of 5.84 are 0.59, both rounded up.
  for (const sum of ["4.19 USD", "1.65 USD", "0.59 USD", "6.43 USD"]) await expect(costs.locator(".sums")).toContainText(sum);
  await check(page, "Products: costs of one");
  await costs.getByRole("button", { name: "Close" }).click();

  // Below the cost, the owner decides after reading how much.
  await page.getByRole("button", { name: `Edit ${name}` }).click();
  await page.getByLabel("Price (USD)").fill("5");
  await page.getByRole("button", { name: "Save product" }).click();
  const question = page.getByRole("alertdialog", { name: "You would lose money with this." });
  await expect(question).toContainText(`${name}: you lose 1.43 USD on each piece`);
  await check(page, "Products: a loss");
  await question.getByRole("button", { name: "Go back" }).click();
  await expect(question).toBeHidden();
  await page.getByRole("button", { name: "Save product" }).click();
  await question.getByRole("button", { name: "Save it all the same" }).click();
  await expect(spoon.getByText("You lose 1.43 USD on each piece")).toBeVisible();

  // The invented marketplace answers with the same price.
  await spoon.locator("details.more > summary").click();
  await spoon.getByRole("button", { name: `Check the supplier’s price of ${name}` }).click();
  await expect(spoon.getByText(/^Supplier’s price looked at on /)).toBeVisible({ timeout: 30_000 });
  await expect(spoon.getByRole("button", { name: /^Check the supplier’s price/ })).toBeHidden();
  expect(problems, problems.join("\n")).toEqual([]);
});

test("the operator limits the looks at suppliers", async ({ page }) => {
  page.setDefaultTimeout(15_000);
  await asOperator(page);
  await page.goto("/operator/earnings");
  const looks = page.getByRole("region", { name: "Searches and looks at suppliers" });
  await looks.getByLabel("Most looks in one month").fill("400");
  await looks.getByRole("button", { name: "Save this limit" }).click();
  await expect(looks.getByRole("row", { name: /^Looks in this month \d+ of 400$/ })).toBeVisible();
  await check(page, "operator-looks");
  expect(problems, problems.join("\n")).toEqual([]);
});
