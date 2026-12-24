import { expect, test, type Page } from "@playwright/test";
import { confirmPlan } from "./steps";

/** Approves a brand and products that are easy to tell apart, and goes to the store's page. */
async function approveAll(page: Page, brand: string, color: string, product: string) {
  await confirmPlan(page);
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
  await page.getByRole("link", { name: "create your store" }).click();
  await expect(page.getByText(`with the look of ${brand}`)).toBeVisible();
}

const frame = (page: Page) => page.frameLocator('iframe[title="Your store"]');

/** The look of the store's main color, as its own page shows it. */
const color = (page: Page) =>
  frame(page).locator("html").evaluate((html) => getComputedStyle(html).getPropertyValue("--primary"));

async function seeStore(page: Page, brand: string, product: string) {
  // It is built twice: once to check it, and once to show it.
  await expect(frame(page).getByRole("link", { name: brand }).first()).toBeVisible({ timeout: 150_000 });
  await frame(page).getByRole("link", { name: "Shop all" }).first().click();
  await expect(frame(page).getByRole("heading", { name: "All products" })).toBeVisible();
  await expect(frame(page).getByRole("link", { name: product }).first()).toBeVisible({ timeout: 20_000 });
}

test("two owners create stores that only they can see", async ({ page, browser }) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");

  // Stopping halfway loses nothing, and trying again makes one store.
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.getByText("Building and checking it.")).toBeVisible();
  await page.getByRole("button", { name: "Cancel this work" }).click();
  await expect(page.getByText("Cancelled. Nothing was lost.")).toBeVisible();
  await page.getByRole("button", { name: "Create my store" }).click();
  await seeStore(page, "Bee & Co", "Morning candle");
  await expect(page.getByText("Only you can see this.")).toBeVisible();
  await page.screenshot({ path: "test-results/preview.png", fullPage: true });

  const other = await browser.newContext({ baseURL: "http://localhost:3100" });
  const second = await other.newPage();
  second.setDefaultTimeout(15_000);
  await approveAll(second, "Night Wax", "#7a1f4b", "Midnight candle");
  await second.getByRole("button", { name: "Create my store" }).click();
  await seeStore(second, "Night Wax", "Midnight candle");

  // One shared storefront, two looks, and nothing of the other store.
  expect(await color(page)).toBe("#1f5c4a");
  expect(await color(second)).toBe("#7a1f4b");
  await expect(frame(page).getByText("Midnight candle")).toHaveCount(0);
  await expect(frame(second).getByText("Morning candle")).toHaveCount(0);

  // The first owner's page and preview are closed to the second owner, and to a visitor.
  const preview = page.frames().find((one) => one.url().includes("preview.localhost"));
  const address = new URL(preview!.url()).origin;
  const visitor = await (await browser.newContext()).newPage();
  for (const stranger of [second, visitor]) {
    const answer = await stranger.goto(address);
    expect(answer!.status()).toBe(403);
    await expect(stranger.getByRole("heading", { name: "This preview is private" })).toBeVisible();
  }
  expect((await second.goto(page.url()))!.status()).toBe(404);

  // The store's code runs apart from the workspace: it can read neither the page nor the account.
  const reached = await preview!.evaluate(async () => {
    const account = await fetch("http://localhost:3100/api/v1/auth/me", { credentials: "include" })
      .then(() => "read", () => "blocked");
    let parent = "blocked";
    try {
      parent = window.parent.document.title;
    } catch {}
    return { account, parent, cookies: document.cookie };
  });
  expect(reached).toEqual({ account: "blocked", parent: "blocked", cookies: "" });

  // Every screen size fits, and opening it again works.
  await page.getByRole("button", { name: "Phone" }).click();
  await expect(page.getByRole("button", { name: "Phone" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Open again" }).click();
  await expect(frame(page).getByRole("link", { name: "Bee & Co" }).first()).toBeVisible({ timeout: 60_000 });
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra).toBe(0);
  }

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/sign-in|\/$/);
  expect((await page.goto(address))!.status()).toBe(403);
});
