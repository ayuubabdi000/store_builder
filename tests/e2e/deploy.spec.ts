import { expect, test, type Page } from "@playwright/test";
import { approveAll } from "./steps";

async function publish(page: Page) {
  await expect(page.getByRole("heading", { name: "Make this store public?" })).toBeVisible();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Publishing version 1" })).toBeVisible();
}

test("an owner publishes a store, and a failure changes nothing", async ({ page, browser }) => {
  test.setTimeout(420_000);
  page.setDefaultTimeout(15_000);
  // The pretend hosting service cannot open the page of a product with this word in its name.
  await approveAll(page, "Bee & Co", "#1f5c4a", "Offline candle");
  const store = page.url().replace(/\/preview$/, "");
  await page.goto(`${store}/deploy`);
  await expect(page.getByRole("heading", { name: "Create your store first" })).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "your store", exact: true }).click();
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.getByRole("main").getByRole("button", { name: "Publish" })).toBeVisible({ timeout: 150_000 });
  await page.goto(`${page.url().replace(/\/preview$/, "")}/deploy`);

  // Nothing happens until the owner has confirmed that it will be public.
  // No form: the page shows what shoppers will see.
  await expect(page.getByText(/^Shoppers will see who is behind this store: Bee & Co, e2e-.*@example\.com\./)).toBeVisible();
  await expect(page.getByLabel("Email for shoppers")).toBeHidden();
  await expect(page.getByText("The store can be built")).toBeVisible();
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Not yet" }).click();
  await expect(page.getByRole("heading", { name: "History" })).toBeHidden();

  await page.getByRole("button", { name: "Publish this version" }).click();
  await publish(page);
  await expect(page.getByText("The new version did not pass its test")).toHaveCount(2, { timeout: 90_000 });
  await expect(page.getByText("Your store is still private.")).toBeVisible();

  await page.goto(`${store}/products`);
  await page.getByRole("button", { name: "Edit Offline candle" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Morning candle");
  await page.getByRole("button", { name: "Save product" }).click();
  await expect(page.getByRole("button", { name: "Edit Morning candle" })).toBeVisible();

  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Try again" }).click();
  await publish(page);
  await expect(page.getByRole("heading", { name: "Published as practice" })).toBeVisible({ timeout: 90_000 });
  await expect(page.getByText(/^https:\/\/bee-co-[0-9a-f]{8}\.example\.test$/)).toBeVisible();
  await expect(page.getByText("Nothing is on the internet")).toBeVisible();
  await expect(page.getByText("Online now")).toBeVisible();
  await expect(page.getByText("Did not go online")).toBeVisible();
  await expect(page.getByRole("button", { name: "Publish this version" })).toBeHidden();
  await page.screenshot({ path: "test-results/deploy.png", fullPage: true });

  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra).toBe(0);
  }

  // A main picture that is kept later reaches the store with a new version.
  await page.goto(`${store}/images`);
  await page.getByRole("button", { name: "Open Main picture" }).click();
  await page.getByRole("button", { name: "Create a new picture" }).click();
  await page.getByRole("button", { name: "Keep this one" }).click();
  await expect(page.getByRole("region", { name: "New draft" })).toBeHidden(); // it is saved
  await page.goto(`${store}/preview`);
  const shown = page.frameLocator('iframe[title="Your store"]').locator(".hero img");
  await page.getByRole("button", { name: "Update my store" }).click();
  await expect(page.getByRole("heading", { name: "Updating your store" })).toBeVisible();
  await expect(shown).toBeVisible({ timeout: 150_000 });
  expect(await shown.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(100);
  await expect(page.getByRole("button", { name: "Update my store" })).toBeHidden();
  await expect(page.getByRole("main").getByRole("button", { name: "Publish" })).toBeVisible({ timeout: 15_000 });
  await page.goto(`${page.url().replace(/\/preview$/, "")}/deploy`);
  await expect(page.getByRole("heading", { name: "Version 2", exact: true })).toBeVisible();

  const visitor = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await visitor.goto(`${store}/deploy`);
  await expect(visitor).toHaveURL(/sign-in/);
  await page.goto("/workspaces");
  await expect(page.getByText("Online", { exact: true })).toBeVisible();
});
