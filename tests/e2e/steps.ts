/** Steps that several journeys start with. */

import { expect, type Page } from "@playwright/test";

export async function submitBrief(page: Page) {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Store name").fill("Candle shop");
  await page.getByRole("button", { name: "Create store" }).click();
  await page.getByLabel("What is your business?").fill("Hand-poured candles made from beeswax.");
  await page.getByLabel("What kind of products?").fill("Candles");
  await page.getByLabel("Who are your customers?").fill("People who like natural homes");
  await page.getByRole("button", { name: "Submit brief" }).click();
  await page.getByRole("link", { name: "business plan" }).click();
}

export async function answer(page: Page) {
  await page.getByLabel("Where do your customers live?").fill("Kenya");
  await page.getByLabel("What is the most you want to buy").fill("20");
  await page.getByRole("button", { name: "Send answers" }).click();
  await expect(page.getByRole("heading", { name: "Products to find" })).toBeVisible();
}

export async function confirmPlan(page: Page) {
  await submitBrief(page);
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await answer(page);
  await page.getByRole("button", { name: "Confirm this plan" }).click();
  await expect(page.getByRole("heading", { name: "Name and words" })).toBeVisible();
}
