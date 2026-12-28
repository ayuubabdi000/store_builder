/** Tax, a receipt for a company, money that went back, and the owner's month (specs/006-complete-product, Story 5). */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { openRealStore, shopAt } from "./real";

test.beforeEach(() => void problems.splice(0));

test("a company gets a receipt with tax, and the owner gets the month", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  const { store, address } = await openRealStore(page);
  await page.goto(`${store}/selling`);
  const tax = page.getByRole("region", { name: "Receipts and tax" });
  await expect(tax.getByText("No tax on your receipts")).toBeVisible();
  await tax.getByRole("button", { name: "Change receipts and tax…" }).click();
  await tax.getByLabel("Tax rate in percent").fill("five");
  await tax.getByRole("button", { name: "Save" }).click();
  await expect(tax.getByText("Write the rate like 5 or 7.5, up to 50.")).toBeVisible();
  await tax.getByLabel("Tax rate in percent").fill("5");
  await tax.getByLabel("Your tax number").fill("SO-123");
  await tax.getByLabel("Your address for receipts").fill("Bakara market, Mogadishu");
  await check(page, "Selling: tax");
  await tax.getByRole("button", { name: "Save" }).click();
  await expect(tax.getByText("5% tax")).toBeVisible();

  const { shopper, button, buy } = await shopAt(browser, address);
  await buy();
  await shopper.getByLabel(/^Name/).first().fill("Amina Yusuf");
  await shopper.getByLabel(/^Phone/).fill("+252 61 7654321");
  await shopper.getByRole("radio", { name: /^Collect it yourself/ }).check();
  await shopper.getByRole("radio", { name: /^EVC Plus/ }).check();
  await shopper.getByText("For a company?").click();
  await shopper.getByLabel(/^Its tax number/).fill("C-77");
  await button("See the full price").click();
  await expect(shopper.getByText("Write the name of the company too")).toBeVisible();
  await shopper.getByLabel(/^Name of the company/).fill("Hodan Trading");
  await check(shopper, "Order: for a company");
  await button("See the full price").click();
  await button(/^Order for/).click();
  await expect(shopper.getByRole("heading", { level: 1, name: /^Pay / })).toBeVisible();
  const mine = shopper.url();
  await expect(shopper.getByRole("link", { name: /^Receipt/ })).toHaveCount(0);

  await page.goto(`${store}/orders/1`);
  await page.getByRole("button", { name: "I received the money…" }).click();
  await page.getByRole("button", { name: "Yes, it arrived" }).click();
  await expect(page.getByRole("button", { name: "It is ready to collect" })).toBeVisible();

  await expect(async () => {
    await shopper.goto(mine);
    await expect(shopper.getByRole("link", { name: "Receipt 1" })).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 20_000 });
  await shopper.getByRole("link", { name: "Receipt 1" }).click();
  await expect(shopper.getByRole("heading", { level: 1, name: "Receipt 1" })).toBeVisible();
  for (const part of ["Hodan Trading", "C-77", "SO-123", "Bakara market, Mogadishu", "Of this, 5% tax"])
    await expect(shopper.getByText(part).first()).toBeVisible();
  await expect(shopper.getByText("Amina")).toHaveCount(0);
  await check(shopper, "Order: a receipt");
  // On paper there is only the receipt.
  await shopper.emulateMedia({ media: "print" });
  await expect(shopper.getByRole("link", { name: "Back to the order" })).toBeHidden();
  await expect(shopper.locator(".paper")).toBeVisible();
  await shopper.emulateMedia({ media: null });

  await page.goto(`${store}/receipts`);
  await expect(page.getByRole("link", { name: "Receipt 1" })).toBeVisible();
  await expect(page.getByText(/of this .* tax/)).toBeVisible();
  await check(page, "Receipts");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download this month" }).click();
  expect((await download).suggestedFilename()).toMatch(/^receipts-20\d\d-\d\d\.zip$/);
  await expect(page.getByText("Your file is ready.")).toBeVisible();
  expect(problems, problems.join("\n")).toEqual([]);
});
