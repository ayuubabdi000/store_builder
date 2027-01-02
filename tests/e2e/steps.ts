/** Steps that several journeys start with. */

import { expect, type Page } from "@playwright/test";
import { newestLink } from "./letters";

/** Opens the link in the message that every new owner gets, and goes to the owner's stores. */
export async function confirmAddress(page: Page, email: string) {
  await page.goto(await newestLink(email));
  await page.getByRole("button", { name: "Yes, confirm it" }).click();
  await page.getByRole("link", { name: "Go to your stores" }).click();
}

/** On the page "Publish": says who is behind the store, instead of the name of the brand. */
export async function sayWho(page: Page) {
  await page.getByRole("button", { name: "Change contact…" }).click();
  await page.getByLabel("Your name, or the name of your business").fill("Bee Keeper");
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByRole("button", { name: "Change contact…" })).toBeVisible();
}

/** A new account with a business idea. The button that makes the plan is on this page. */
export async function submitBrief(page: Page) {
  const email = `e2e-${crypto.randomUUID()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  await confirmAddress(page, email);
  await page.getByRole("button", { name: "I only have an idea" }).click();
  await page.getByRole("button", { name: "Create store" }).click();
  await page.getByLabel("What is your business?").fill("Hand-poured candles made from beeswax.");
  await page.getByText("More details, if you like").click();
  await page.getByLabel("What kind of products?").fill("Candles");
  await page.getByLabel("Who are your customers?").fill("People who like natural homes");
  await expect(page.getByText("All changes saved")).toBeVisible();
}

export const openStep = (page: Page, name: string) =>
  page.getByRole("navigation", { name: "Steps" }).getByRole("link", { name: new RegExp(`^${name}\\b`) }).click();

/** Waits until the plan is there. */
export async function planned(page: Page) {
  await expect(page.getByRole("heading", { name: "Here is your plan" })).toBeVisible();
}

/** Waits until the brand is there. */
export async function branded(page: Page) {
  await expect(page.getByRole("button", { name: "Approve this brand" })).toBeVisible();
}

/** The talk shows a plan or a brand in short. This opens every detail of it. */
export async function openDetails(page: Page) {
  await page.getByRole("button", { name: "Change the details" }).click();
}

export async function confirmPlan(page: Page) {
  await submitBrief(page);
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await planned(page);
  await page.getByRole("button", { name: "Confirm this plan" }).click();
  await branded(page);
}

/** Approves a brand and products that are easy to tell apart, and goes to the store's page. */
export async function approveAll(page: Page, brand: string, color: string, product: string) {
  await confirmPlan(page);
  await openDetails(page);
  await page.getByLabel("Store name").fill(brand);
  await page.getByLabel("Main color").fill(color);
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.getByRole("button", { name: "Approve this brand" }).click();
  await expect(page.getByText("Your brand is approved.")).toBeVisible();
  const store = page.url().replace(/brand$/, "preview");
  await page.goto(store);
  await expect(page.getByRole("heading", { name: "Approve your brand and products first" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Approve your brand" })).toBeHidden();
  await page.getByRole("link", { name: "Approve your products" }).click();

  const first = page.locator(".product h3").first();
  await page.getByRole("button", { name: `Edit ${await first.textContent()}` }).click();
  await page.getByLabel("Name", { exact: true }).fill(product);
  await page.getByRole("button", { name: "Save product" }).click();
  await page.getByRole("button", { name: /^Approve \d+ products$/ }).click();
  await page.getByRole("link", { name: "go to your store" }).click();
  await expect(page.getByText(`a design that fits ${brand}`)).toBeVisible();
}
