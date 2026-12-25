/** The menu with a store's nine steps, as described in contracts/menu-ui.md (FR-105 to FR-110). */

import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { confirmPlan } from "./steps";

const NAMES = ["Brief", "Plan", "Brand", "Products", "Pictures", "Your store", "Change the look", "Publish", "Test orders"];
const menu = (page: Page) => page.getByRole("navigation", { name: "Steps" });
const step = (page: Page, name: string) => menu(page).getByRole("link", { name: new RegExp(`^${name}\\b`) });

test("the menu shows every step, leads everywhere, and follows the work", async ({ page, browser }) => {
  test.setTimeout(120_000);
  await confirmPlan(page);
  await expect(menu(page).getByRole("link")).toHaveCount(9);
  for (const [at, name] of NAMES.entries()) await expect(menu(page).getByRole("link").nth(at)).toContainText(name);

  // Each state has words, not only a sign, and the open step is marked.
  await expect(step(page, "Brief")).toHaveAccessibleName("Brief done");
  await expect(step(page, "Brand")).toHaveAccessibleName("Brand waiting for you");
  await expect(step(page, "Publish")).toHaveAccessibleName("Publish not possible yet");
  await expect(menu(page).locator('[aria-current="page"]')).toHaveText(/^Brand/);
  await expect(page.getByRole("banner")).toContainText("Step 3 of 9");

  // It changes without loading the page again.
  await page.evaluate(() => Object.assign(window, { same: true }));
  await page.getByRole("button", { name: "Approve this brand" }).click();
  await expect(step(page, "Brand")).toHaveAccessibleName("Brand done");
  await step(page, "Products").click();
  await expect(page.getByRole("heading", { name: /^\d+ products$/ })).toBeVisible();
  await expect(page.getByRole("banner")).toContainText("Step 4 of 9");
  expect(await page.evaluate(() => "same" in window)).toBe(true);

  // Every step that is not possible yet says what to do first.
  for (const [name, first] of [
    ["Your store", "Approve your brand and products first"],
    ["Change the look", "Create your store first"],
    ["Publish", "Create your store first"],
    ["Test orders", "There are no orders yet."],
  ] as const) {
    await step(page, name).click();
    await expect(page.getByRole("main").getByText(first)).toBeVisible();
    await expect(step(page, name)).toHaveAttribute("aria-current", "page");
  }
  const orders = page.url();

  // Another store, and back.
  const stores = page.getByRole("navigation", { name: "Stores" });
  await stores.getByRole("link", { name: "All stores" }).click();
  await expect(page.getByRole("heading", { name: "What will you sell?" })).toBeVisible();
  await expect(menu(page)).toHaveCount(0);
  await page.getByLabel("Store name").fill("Second shop");
  await page.getByRole("button", { name: "Create store" }).click();
  await expect(page.getByRole("heading", { name: "Second shop" })).toBeVisible();
  await expect(step(page, "Brief")).toHaveAccessibleName("Brief waiting for you");
  await stores.getByRole("link", { name: "Candle shop" }).click();
  await expect(step(page, "Brief")).toHaveAccessibleName("Brief done");
  await expect(stores.getByRole("link", { name: "Second shop" })).toBeVisible();

  // On a phone, with only a keyboard.
  await page.goto(orders);
  await page.setViewportSize({ width: 360, height: 700 });
  await expect(menu(page)).toHaveCount(0);
  await expect(page.getByRole("banner")).toContainText("Test orders");
  await expect(page.getByRole("banner").getByText("Step 9 of 9")).toBeVisible();
  const button = page.getByRole("button", { name: "Menu" });
  await button.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Menu" });
  await expect(menu(page).getByRole("link")).toHaveCount(9);
  for (let presses = 0; presses < 30; presses++) {
    await page.keyboard.press("Tab");
    // Between the last and the first entry, the browser itself may have the focus, but never the page behind.
    expect(await page.evaluate(() => document.activeElement === document.body || !!document.activeElement?.closest("dialog"))).toBe(true);
  }
  const low = await dialog.locator("a, button").evaluateAll((all) => all.filter((one) => one.getBoundingClientRect().height < 43.5).length);
  expect(low).toBe(0);
  const found = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(found.violations.map((one) => one.id)).toEqual([]);
  if (process.env.PICTURES) await page.screenshot({ path: `${process.env.PICTURES}/Open menu-360.png` });
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(button).toBeFocused();
  await button.click();
  await page.mouse.click(350, 400); // beside the menu
  await expect(dialog).toBeHidden();
  await button.click();
  await dialog.getByRole("button", { name: "Close" }).click();
  await button.click();
  await step(page, "Pictures").click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("heading", { name: "Pictures", level: 1 })).toBeVisible();

  // Without an answer about the steps, the page works and the menu has no marks.
  await page.setViewportSize({ width: 1440, height: 800 });
  await page.route("**/steps", (route) => route.abort());
  await step(page, "Brand").click();
  await expect(page.getByRole("heading", { name: "Name and words" })).toBeVisible();
  await expect(menu(page).getByText("done")).toHaveCount(0);
  await expect(menu(page).getByRole("link")).toHaveCount(9);

  // Somebody else sees neither the store nor its name.
  const other = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await other.goto("/register");
  await other.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await other.getByLabel("Password").fill("a long test password");
  await other.getByRole("button", { name: "Create account" }).click();
  await expect(other.getByRole("link", { name: "All stores" })).toBeVisible();
  await expect(other.getByText("Candle shop")).toHaveCount(0);
  expect((await other.goto(orders))!.status()).toBe(404);
  await expect(other.getByText("Candle shop")).toHaveCount(0);

  // The cards say how far each store is, and open it.
  await page.goto("/workspaces");
  const card = (name: string) => page.getByRole("main").or(page.getByRole("region", { name: "Your stores" })).getByRole("listitem").filter({ hasText: name });
  await expect(card("Candle shop")).toContainText("Brief submitted");
  await expect(card("Second shop")).toContainText("Brief not finished");
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const cards = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
    expect(cards.violations.map((one) => one.id)).toEqual([]);
    if (process.env.PICTURES) await page.screenshot({ path: `${process.env.PICTURES}/Stores-${width}.png`, fullPage: true });
  }
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/sign-in/);
});
