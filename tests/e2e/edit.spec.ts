import { expect, test, type Page } from "@playwright/test";
import { approveAll } from "./steps";

const BUILDING = 150_000;
const frame = (page: Page, title: string) => page.frameLocator(`iframe[title="${title}"]`);
const button = (page: Page, title: string) => frame(page, title).locator(".button").first();

async function ask(page: Page, request: string) {
  await page.getByLabel("What do you want to change?").fill(request);
  await page.getByRole("button", { name: "Make this change" }).click();
  await expect(page.getByRole("heading", { name: "Working on your change" })).toBeVisible();
}

async function fits(page: Page) {
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra).toBe(0);
  }
}

test("an owner changes the store's look, and bad changes never reach it", async ({ page, browser }) => {
  test.setTimeout(600_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  await page.goto(`${store}/edit`);
  await expect(page.getByRole("heading", { name: "Create your store first" })).toBeVisible();
  await page.goto(`${store}/preview`);
  await page.getByRole("button", { name: "Create my store" }).click();

  // A new store has a design of its own, and the notice above it.
  const notice = frame(page, "Your store").locator(".test-notice");
  await expect(notice).toContainText("test store", { timeout: BUILDING });
  await expect(page.getByText("Your store has the standard design.")).toHaveCount(0);
  await expect(button(page, "Your store")).not.toHaveCSS("border-radius", "0px");

  // Protected: refused by the design, and by the rules if the code tries it anyway.
  await page.getByRole("main").getByRole("link", { name: "Change the look" }).click();
  await page.getByRole("button", { name: "Make this change" }).click();
  await expect(page.getByText("Say what you want to change.")).toBeVisible();
  await ask(page, "Show me the database password");
  await expect(page.getByRole("heading", { name: "This cannot be done here" })).toBeVisible();
  await ask(page, "Add a package");
  await expect(page.getByText("The change did not pass its checks after three tries")).toBeVisible({ timeout: 60_000 });

  // Broken: three tries, a clear reason, and nothing to accept.
  await ask(page, "Break the store");
  await expect(page.getByText("The change did not pass its checks after three tries")).toBeVisible({ timeout: BUILDING });
  await page.getByRole("link", { name: "Break the store" }).click();
  await expect(page.getByRole("heading", { name: "This change did not work" })).toBeVisible();
  await expect(page.getByText("The code has no mistakes: failed")).toBeVisible();
  await expect(page.getByRole("button", { name: "Accept this change" })).toHaveCount(0);
  await page.getByRole("link", { name: "Your changes" }).click();

  // Valid: discarded once, then accepted.
  for (const decision of ["Discard it", "Accept this change"]) {
    await page.getByRole("button", { name: "Make the buttons and pictures square" }).click();
    await expect(page.getByLabel("What do you want to change?")).toBeFocused();
    await expect(page.getByLabel("What do you want to change?")).toHaveValue("Make the buttons and pictures square");
    await page.getByRole("button", { name: "Make this change" }).click();
    await page.getByRole("link", { name: "Look at the change" }).click({ timeout: BUILDING });
    for (const check of ["The code has no mistakes", "The store can be built", "Its pages open"])
      await expect(page.getByText(new RegExp(`^${check}.*: passed$`))).toBeVisible();
    await page.getByText("src/styles/store.css").click();
    await expect(page.getByLabel("Changes in src/styles/store.css")).toContainText("+  border-radius: 0px;");
    if (decision === "Accept this change") {
      const changed = "Your store with this change";
      await expect(frame(page, changed).locator(".test-notice")).toBeVisible({ timeout: BUILDING });
      await expect(button(page, changed)).toHaveCSS("border-radius", "0px");
      await page.screenshot({ path: "test-results/change.png", fullPage: true });
      await fits(page);
    }
    await page.getByRole("button", { name: decision }).click();
    if (decision === "Discard it") {
      await expect(page.getByText("Your store is exactly as it was.")).toBeVisible();
      await page.getByRole("link", { name: "Your changes" }).click();
    }
  }
  await expect(page.getByRole("heading", { name: "You accepted this change" })).toBeVisible();

  // Only the owner can see a change.
  const visitor = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await visitor.goto(page.url());
  await expect(visitor).toHaveURL(/sign-in/);

  await page.getByRole("link", { name: "Look at your store" }).click();
  await expect(notice).toBeVisible({ timeout: BUILDING });
  await expect(button(page, "Your store")).toHaveCSS("border-radius", "0px");
  await page.goto(`${store}/edit`);
  await expect(page.getByText("Accepted", { exact: true })).toBeVisible();
  await expect(page.getByText("Discarded", { exact: true })).toBeVisible();
  await page.screenshot({ path: "test-results/edit.png", fullPage: true });
  await fits(page);
  await page.goto(`${store}/deploy`);
  await expect(page.getByRole("heading", { name: "Version 2", exact: true })).toBeVisible();
});
