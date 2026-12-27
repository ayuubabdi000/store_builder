import { expect, test, type Page } from "@playwright/test";
import { approveAll, sayWho } from "./steps";

const BUILDING = 200_000;

async function fits(page: Page) {
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra, `at ${width} pixels`).toBe(0);
  }
}

test("a shopper places a test order, which only that store's owner sees", async ({ page, browser }) => {
  test.setTimeout(600_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  await page.getByRole("button", { name: "Create my store" }).click();

  // A preview shows the cart, but nobody can order there.
  const preview = page.frameLocator('iframe[title="Your store"]');
  await preview.getByRole("link", { name: "Cart", exact: true }).click({ timeout: BUILDING });
  await expect(preview.getByText("The cart opens when the store is published.")).toBeVisible();

  await page.goto(`${store}/orders`);
  await expect(page.getByText("There are no orders yet.")).toBeVisible();
  await page.goto(`${store}/deploy`);
  await sayWho(page);
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: BUILDING });
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;

  // The shopper has no account.
  const shopper = await (await browser.newContext()).newPage();
  shopper.setDefaultTimeout(15_000);
  const asked: string[] = [];
  shopper.on("request", (request) => asked.push(request.url()));
  await shopper.goto(`${address}/products`);
  await shopper.getByRole("link", { name: "Morning candle" }).click();
  await shopper.getByLabel("Quantity").selectOption("2");
  await shopper.getByRole("button", { name: "Add to cart" }).click();
  await expect(shopper.getByText("Added to your cart.")).toBeVisible();
  const product = shopper.url();

  await shopper.goto(`${address}/products`);
  const second = shopper.locator("main a.card").filter({ hasNotText: "Morning candle" }).first();
  await second.click();
  await expect(shopper).toHaveURL(/\/products\/[a-z0-9-]+$/);
  for (const group of await shopper.locator("main fieldset").all())
    await group.locator(".pill:not(.gone)").first().click();
  await shopper.getByRole("button", { name: "Add to cart" }).click();
  await shopper.getByRole("link", { name: "View cart" }).click();
  await expect(shopper.locator(".cart-lines li")).toHaveCount(2);
  await expect(shopper.locator(".cart-count")).toHaveText(/^3/);
  await shopper.getByLabel("Quantity of Morning candle").selectOption("3");
  await expect(shopper.locator(".cart-count")).toHaveText(/^4/);
  await shopper.screenshot({ path: "test-results/cart.png", fullPage: true });
  await fits(shopper);

  // The owner changes a price while the shopper is at the checkout.
  await shopper.getByRole("link", { name: "Go to checkout" }).click();
  await expect(shopper.getByText("Nothing will be charged or shipped")).toBeVisible();
  await expect(shopper.locator("form input")).toHaveCount(2); // a name and an email address, and no card
  await page.goto(`${store}/products`);
  await page.getByRole("button", { name: "Edit Morning candle" }).click();
  await page.getByLabel("Price (USD)").fill("50");
  await page.getByRole("button", { name: "Save product" }).click();
  await expect(page.getByRole("button", { name: "Edit Morning candle" })).toBeVisible();

  await shopper.getByRole("button", { name: "Place test order" }).click();
  await expect(shopper.getByText("Enter your name")).toBeVisible();
  await expect(shopper.getByLabel("Name")).toBeFocused();
  await shopper.getByLabel("Name").fill("Asha Noor");
  await shopper.getByLabel("Email").fill("asha@example.com");
  await shopper.getByRole("button", { name: "Place test order" }).click();
  await expect(shopper.getByText("Something in your cart changed.")).toBeVisible();
  await expect(shopper.locator(".summary li").first()).toContainText("$150");
  await expect(shopper.getByLabel("Name")).toHaveValue("Asha Noor");
  await shopper.screenshot({ path: "test-results/checkout.png", fullPage: true });
  await fits(shopper);

  await shopper.getByRole("button", { name: "Place test order" }).dblclick();
  await expect(shopper.getByRole("heading", { name: "Test order 1 is recorded" })).toBeFocused();
  await expect(shopper.getByText("Nothing will be charged, and nothing will be shipped.")).toBeVisible();
  await expect(shopper.locator(".summary li").first()).toContainText("3 × Morning candle");
  await expect(shopper.locator(".cart-count")).toHaveCount(0);
  await shopper.screenshot({ path: "test-results/confirmation.png", fullPage: true });

  // The key of the cart is hidden from the page, and the browser contacted nothing but the store.
  expect(await shopper.evaluate(() => document.cookie)).toBe("");
  expect(asked.filter((one) => !one.startsWith(address) && !one.startsWith("data:"))).toEqual([]);

  await page.goto(`${store}/orders`);
  await expect(page.getByRole("row", { name: /^Order 1 Test/ })).toBeVisible();
  await expect(page.locator(".orders tbody tr")).toHaveCount(1);
  await expect(page.getByRole("navigation", { name: "Steps" }).getByRole("link", { name: /^Test orders/ })).toHaveAccessibleName("Test orders 1 new waiting for you");
  await expect(page.getByText("asha@example.com")).toBeVisible();
  await expect(page.getByText("3 × Morning candle")).toBeVisible();
  // A table on a computer, and one block for each order on a phone.
  const shape = () => page.locator(".orders tbody tr").evaluate((row) => getComputedStyle(row).display);
  await page.setViewportSize({ width: 1440, height: 800 });
  await expect(page.getByRole("columnheader")).toHaveText(["Order", "Shopper", "Products", "When", "Total"]);
  expect(await shape()).toBe("table-row");
  await page.setViewportSize({ width: 360, height: 800 });
  expect(await shape()).toBe("grid");
  await expect(page.getByRole("cell")).toHaveCount(4);
  await expect(page.locator("main button, main input")).toHaveCount(1); // only the details can be deleted
  await page.screenshot({ path: "test-results/orders.png", fullPage: true });
  await fits(page);

  // Removing the product from the store does not change the order.
  await page.goto(`${store}/products`);
  page.on("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Remove Morning candle" }).click();
  await expect(page.getByRole("heading", { name: "Morning candle" })).toBeHidden();
  expect((await shopper.goto(product))!.status()).toBe(404);
  await page.goto(`${store}/orders`);
  await expect(page.getByText("3 × Morning candle")).toBeVisible();

  // The owner deletes the shopper's details early. The order stays.
  await page.getByRole("button", { name: "Delete details of order 1" }).click();
  await expect(page.getByText("Name and email deleted")).toBeVisible();
  await expect(page.getByText("asha@example.com")).toBeHidden();
  await expect(page.getByRole("row", { name: /^Order 1 Test/ })).toBeVisible();

  // Another owner cannot see any of it.
  const other = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await other.goto("/register");
  await other.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await other.getByLabel("Password").fill("a long test password");
  await other.getByRole("button", { name: "Create account" }).click();
  await expect(other.getByLabel("Store name")).toBeVisible();
  expect((await other.goto(`${store}/orders`))!.status()).toBe(404);
});
