/** Products from a table: looking, mistakes, saving, and bringing it in again (specs/006-complete-product, Story 6). */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { approveAll } from "./steps";

test.beforeEach(() => void problems.splice(0));

const file = (text: string) => ({ name: "products.csv", mimeType: "text/csv", buffer: Buffer.from(text) });

test("an owner brings in a table, corrects a mistake, and changes a price", async ({ page }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  await page.goto(page.url().replace(/preview$/, "products"));
  await page.getByText("More ways to add").click();
  await page.getByRole("link", { name: "Bring in a table" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Products from a table" })).toBeVisible();
  const [example] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Download the example" }).click()]);
  expect(example.suggestedFilename()).toBe("example.csv");

  const input = page.getByLabel("CSV file, up to 1 megabyte");
  await input.setInputFiles(file("name,cost\nJar,5\n"));
  await expect(page.getByText("“cost” is not known")).toBeVisible();
  await input.setInputFiles(file("number,name,price,pieces\nJ-1,Honey jar,6.50,4\nS-1,Spoon,free,\n,Morning candle,99,\n"));
  await expect(page.getByRole("heading", { name: "Nothing is saved yet: 1 new product, 1 known one, 1 mistake" })).toBeFocused();
  await expect(page.getByText("Write a price such as 12.50.")).toBeVisible();
  await expect(page.getByText("now: 99.00")).toBeVisible();
  await check(page, "Products from a table");
  const [wrong] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download the rows to correct" }).click()]);
  expect(wrong.suggestedFilename()).toBe("to-correct.csv");
  // The known one stays as it is.
  await page.getByLabel("Change them as in the table").uncheck();
  await page.getByRole("button", { name: "Save 1 product" }).click();
  await expect(page.getByRole("heading", { name: "Saved: 1 new product, 0 changed" })).toBeFocused();
  await check(page, "Products from a table: saved");

  // The same number with another price is the same product.
  await input.setInputFiles(file("number,name,price\nJ-1,Honey jar,7\n"));
  await page.getByRole("button", { name: "Save 1 product" }).click();
  await expect(page.getByRole("heading", { name: "Saved: 0 new products, 1 changed" })).toBeVisible();
  await page.getByRole("link", { name: "Back to your products" }).click();
  const jar = page.locator(".product").filter({ hasText: "Honey jar" });
  await expect(jar).toHaveCount(1);
  await expect(jar).toContainText("$7");
  await expect(page.locator(".product").filter({ hasText: "Morning candle" })).not.toContainText("99");
  await expect(page.getByRole("button", { name: "Approve 1 product" })).toBeVisible();
  expect(problems, problems.join("\n")).toEqual([]);
});
