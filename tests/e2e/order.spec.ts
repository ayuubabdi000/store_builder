import { expect, test, type Page } from "@playwright/test";
import { sayYes } from "./check";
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

  // Without an order, the dashboard says how to make one.
  await page.goto("/workspaces");
  await page.locator(".stores").getByRole("link", { name: "Bee & Co" }).click();
  await expect(page).toHaveURL(/\/overview$/); // a published store opens where its owner runs it
  await expect(page.getByRole("heading", { name: "Your first order" })).toBeVisible();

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
  // For more orders later, without the pages.
  const bought = await shopper.evaluate(async () => ((await (await fetch("/shop-api/cart")).json()) as { items: { product_id: string }[] }).items[0]!.product_id);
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

  // Two more shoppers.
  for (const name of ["Yusuf Ali", "Hodan Warsame"]) {
    const made = await shopper.evaluate(
      async ([product_id, name]) => {
        const send = (method: string, path: string, body: unknown) =>
          fetch(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        await send("PUT", "/shop-api/cart/items", { product_id, variant_id: null, quantity: 1 });
        const { price_check } = await (await fetch("/shop-api/cart")).json();
        return (await send("POST", "/shop-api/orders", { name, email: `${name!.split(" ")[0]!.toLowerCase()}@example.com`, price_check })).status;
      },
      [bought, name],
    );
    expect(made).toBe(201);
  }

  // The owner runs the store in its admin.
  await page.goto(`${store}/deploy`);
  await page.getByRole("link", { name: /^Run your store.*3 to do$/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Bee & Co" })).toBeVisible();
  const whole = 3 * 50 + 2 * 50; // three candles for one shopper, and one each for two
  await expect(page.getByRole("main").getByText("Online", { exact: true })).toBeVisible();
  await expect(page.locator(".sums-big")).toContainText("3 orders");
  const sold = Number((await page.locator(".sums-big").getByRole("listitem").filter({ hasText: "sold" }).textContent())!.match(/\$([\d.]+) sold/)![1]);
  expect(sold).toBeGreaterThan(whole); // and the first shopper's second product
  const table = page.getByRole("table", { name: "Sales in the last 7 days" });
  await expect(table.getByRole("row")).toHaveCount(8);
  await expect(table.getByRole("row").last()).toContainText("3 orders");
  await expect(page.locator(".best li").first()).toContainText("Morning candle");
  await expect(page.locator(".best li").first()).toContainText("5 sold");
  await page.setViewportSize({ width: 1440, height: 800 });
  await page.screenshot({ path: "test-results/dashboard-1440.png", fullPage: true });
  await page.getByRole("button", { name: "Last 30 days" }).click();
  await expect(page.getByRole("table", { name: "Sales in the last 30 days" }).getByRole("row")).toHaveCount(31);
  await fits(page);
  await page.setViewportSize({ width: 360, height: 800 });
  // Every bar is inside its box, also the last one.
  const cut = () =>
    page.locator(".week").evaluate((box) => {
      const { left, right } = box.getBoundingClientRect();
      return [...box.querySelectorAll(".bars i, .bars span")].filter((one) => one.getBoundingClientRect().left < left || one.getBoundingClientRect().right > right).length;
    });
  expect(await cut()).toBe(0);
  await page.screenshot({ path: "test-results/dashboard-360.png", fullPage: true });
  await page.getByRole("button", { name: "Last 7 days" }).click();
  // The bar has the sum without cents. Which product was the second one depends on the search.
  await expect(page.locator(".week .bars").getByText(`$${Math.round(sold)}`, { exact: true })).toBeVisible();
  expect(await cut()).toBe(0);
  await page.screenshot({ path: "test-results/dashboard-360-week.png", fullPage: true });
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.getByRole("link", { name: /^3 new orders/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Orders" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Admin" }).getByRole("link", { name: /^Orders/ })).toHaveAccessibleName("Orders 3 to do waiting for you");
  await expect(page.getByText("Every order is a test.")).toBeVisible();
  const cards = page.locator(".order-card");
  const show = (name: string) => page.getByRole("navigation", { name: "Show" }).getByRole("link", { name: new RegExp(`^${name}`) });
  await expect(cards).toHaveCount(3);
  await expect(cards.last()).toContainText("3 × Morning candle");
  await expect(cards.first()).toContainText("Hodan Warsame"); // the newest first
  await page.screenshot({ path: "test-results/orders-1440.png", fullPage: true });

  // Done, and back. What happened is said, and the keyboard is there.
  await page.getByRole("button", { name: "Mark as done order 3" }).click();
  await expect(page.getByText("Order 3 is done.")).toBeVisible();
  await expect(page.locator(".said")).toBeFocused();
  await expect(cards).toHaveCount(2);
  await expect(show("Done")).toHaveText("Done 1");
  await show("Done").click();
  await expect(cards).toHaveCount(1);
  await expect(show("Done")).toHaveAttribute("aria-current", "true");
  await page.getByRole("button", { name: "Put back to new order 3" }).click();
  await expect(page.getByText("There is nothing here at the moment.")).toBeVisible();

  // Canceling asks first, and the question follows the keyboard.
  await show("New").click();
  await page.getByRole("button", { name: "Cancel… order 2" }).click();
  await expect(page.getByRole("button", { name: "No, keep it" })).toBeFocused();
  await page.screenshot({ path: "test-results/orders-cancel.png", fullPage: true });
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Cancel… order 2" })).toBeFocused();

  // Another window was faster.
  const second_window = await page.context().newPage();
  await second_window.goto(`${store}/orders/2`);
  await second_window.getByRole("button", { name: "Mark as done order 2" }).click();
  await expect(second_window.getByText("Marked as done")).toBeVisible();
  await page.getByRole("button", { name: "Cancel… order 2" }).click();
  await page.getByRole("button", { name: "Yes, cancel it" }).click();
  await expect(show("Done")).toHaveText("Done 1");
  await expect(page.getByText("This order was changed in the meantime.")).toBeVisible(); // although its card is gone
  await expect(show("Canceled")).toHaveText("Canceled 0");
  await second_window.getByRole("button", { name: "Put back to new order 2" }).click();
  await second_window.getByRole("button", { name: "Cancel… order 2" }).click();
  await second_window.getByRole("button", { name: "Yes, cancel it" }).click();
  await expect(second_window.locator("main .tag")).toHaveText("Canceled");
  await expect(second_window.getByRole("button", { name: /^(Mark as|Put back|Cancel…)/ })).toHaveCount(0);
  await second_window.close();

  // Finding an order. What was typed is in no address.
  await page.goto(`${store}/orders`);
  const field = page.getByRole("searchbox", { name: "Find an order" });
  await field.fill("ASHA");
  await field.press("Enter");
  await expect(page.getByText("1 order found for “ASHA”.")).toBeVisible();
  await expect(cards).toHaveCount(1);
  expect(page.url()).not.toMatch(/asha/i);
  await field.fill("#2");
  await field.press("Enter");
  await expect(cards).toContainText("Yusuf Ali");
  await field.fill("nobody");
  await field.press("Enter");
  await expect(page.getByText("0 orders found")).toBeVisible();
  await page.getByRole("button", { name: "Show all again" }).click();
  await expect(cards).toHaveCount(2);
  await fits(page);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: "test-results/orders-360.png", fullPage: true });

  // One order.
  await page.getByRole("link", { name: "Order 1", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Order 1" })).toBeVisible();
  await expect(page.getByText("asha@example.com")).toBeVisible();
  await expect(page.locator("main input")).toHaveCount(0); // products, prices, and sums cannot be changed
  await page.screenshot({ path: "test-results/order-360.png", fullPage: true });
  await fits(page);
  await page.screenshot({ path: "test-results/order-1440.png", fullPage: true });

  // Counting pieces. Order 2 was canceled before anything was counted.
  await page.setViewportSize({ width: 1280, height: 800 });
  const admin = page.getByRole("navigation", { name: "Admin" });
  await admin.getByRole("link", { name: "Stock" }).click();
  await page.getByRole("button", { name: "Start counting Morning candle" }).click();
  const pieces = page.getByLabel("Pieces of Morning candle");
  await expect(pieces).toBeFocused();
  await shopper.goto(product);
  await expect(shopper.getByRole("button", { name: "Add to cart" })).toBeEnabled(); // nothing is sold out before a number is written
  await pieces.fill("many");
  await expect(page.getByText("Write a whole number")).toBeVisible();
  await pieces.fill("4");
  await expect(page.getByText("Saved: Morning candle, 4 pieces.")).toBeVisible();
  for (let press = 0; press < 2; press++) await page.getByRole("button", { name: "One less of Morning candle" }).click();
  await expect(page.getByText("Saved: Morning candle, 2 pieces.")).toBeVisible(); // two quick presses
  await expect(page.locator(".row").filter({ hasText: "Morning candle" })).toContainText("Almost sold out");

  // The store is still the version from the beginning, and follows at once.
  await shopper.goto(product);
  await shopper.getByLabel("Quantity").selectOption("3");
  await shopper.getByRole("button", { name: "Add to cart" }).click();
  await expect(shopper.getByText("Only 2 left.")).toBeVisible();
  await shopper.getByLabel("Quantity").selectOption("2");
  await shopper.getByRole("button", { name: "Add to cart" }).click();
  await shopper.getByRole("link", { name: "View cart" }).click();
  await shopper.getByRole("link", { name: "Go to checkout" }).click();
  await shopper.getByLabel("Name").fill("Omar Jama");
  await shopper.getByLabel("Email").fill("omar@example.com");
  await shopper.getByRole("button", { name: "Place test order" }).click();
  await expect(shopper.getByRole("heading", { name: "Test order 4 is recorded" })).toBeVisible();
  await shopper.goto(product);
  await expect(shopper.getByText("This product is not available now.")).toBeVisible();
  await expect(shopper.getByRole("button", { name: "Add to cart" })).toBeDisabled();

  // The owner's page still shows 2. Changing it does not overwrite the order.
  await page.getByRole("button", { name: "One more of Morning candle" }).click();
  await expect(page.getByText("This number changed in the meantime")).toBeVisible();
  await expect(pieces).toHaveValue("0");
  await expect(admin.getByRole("link", { name: "Stock" })).toHaveAccessibleName("Stock 1 out waiting for you");
  // On a computer, all buttons stand below each other at the right.
  await page.setViewportSize({ width: 1440, height: 800 });
  const ends = await page.locator(".count").evaluateAll((all) => all.map((one) => Math.round(one.getBoundingClientRect().right)));
  expect(new Set(ends).size).toBe(1);
  await page.screenshot({ path: "test-results/stock-1440.png", fullPage: true });
  await fits(page);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: "test-results/stock-360.png", fullPage: true });
  await page.setViewportSize({ width: 1280, height: 800 });
  await admin.getByRole("link", { name: "Dashboard" }).click();
  await page.getByRole("link", { name: /^1 product is sold out/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Stock" })).toBeVisible();

  // Canceling returns the two pieces.
  await page.goto(`${store}/orders/4`);
  await page.getByRole("button", { name: "Cancel… order 4" }).click();
  await page.getByRole("button", { name: "Yes, cancel it" }).click();
  await expect(page.locator("main .tag")).toHaveText("Canceled");
  await page.goto(`${store}/stock`);
  await expect(pieces).toHaveValue("2");
  await shopper.goto(product);
  await expect(shopper.getByRole("button", { name: "Add to cart" })).toBeEnabled();
  await page.getByRole("button", { name: "Stop counting Morning candle" }).click();
  await expect(page.getByText("Morning candle is not counted any more.")).toBeVisible();

  // Removing the product from the store does not change the order.
  await page.goto(`${store}/products`);
  await sayYes(page);
  await page.getByRole("button", { name: "Remove Morning candle" }).click();
  await expect(page.getByRole("heading", { name: "Morning candle" })).toBeHidden();
  expect((await shopper.goto(product))!.status()).toBe(404);
  await page.goto(`${store}/orders/1`);
  await expect(page.getByRole("rowheader", { name: "Morning candle" })).toBeVisible();

  // The owner deletes the shopper's details early. The order stays.
  await page.getByRole("button", { name: "Delete details of order 1" }).click();
  await expect(page.getByText("Name and email deleted")).toBeVisible();
  await expect(page.getByText("asha@example.com")).toBeHidden();
  await expect(page.getByRole("rowheader", { name: "Morning candle" })).toBeVisible();

  // Customers: Asha's details are gone already. One more order, so that Hodan has two.
  await shopper.goto(`${address}/products`);
  await shopper.locator("main a.card").first().click();
  await expect(shopper).toHaveURL(/\/products\/[a-z0-9-]+$/);
  for (const group of await shopper.locator("main fieldset").all()) await group.locator(".pill:not(.gone)").first().click();
  await shopper.getByRole("button", { name: "Add to cart" }).click();
  await shopper.getByRole("link", { name: "View cart" }).click();
  await shopper.getByRole("link", { name: "Go to checkout" }).click();
  await shopper.getByLabel("Name").fill("Hodan W.");
  await shopper.getByLabel("Email").fill("HODAN@example.com");
  await shopper.getByRole("button", { name: "Place test order" }).click();
  await expect(shopper.getByRole("heading", { name: "Test order 5 is recorded" })).toBeVisible();
  await page.getByRole("navigation", { name: "Admin" }).getByRole("link", { name: "Customers" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Customers" })).toBeVisible();
  const person = page.locator(".person");
  await expect(person).toHaveCount(3);
  await expect(person.first()).toContainText("Hodan W."); // who ordered last comes first
  await expect(person.first()).toContainText("2 orders");
  await expect(page.getByText("1 order no longer has a name.")).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 800 });
  await page.screenshot({ path: "test-results/customers-1440.png", fullPage: true });
  await fits(page);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: "test-results/customers-360.png", fullPage: true });
  await page.getByRole("link", { name: "Hodan W." }).click();
  await expect(page.locator(".order-card")).toHaveCount(2);
  expect(page.url()).toMatch(/\/customers\/5$/); // neither a name nor an email address
  await expect(page).not.toHaveTitle(/Hodan/);
  await fits(page);
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.getByRole("button", { name: "Forget this shopper…" }).click();
  await expect(page.getByRole("button", { name: "No, keep them" })).toBeFocused();
  await page.screenshot({ path: "test-results/customer-1280.png", fullPage: true });
  await page.getByRole("button", { name: "Yes, forget" }).click();
  await expect(page).toHaveURL(/\/customers$/);
  await expect(person).toHaveCount(2);
  await expect(page.getByText("3 orders no longer have a name.")).toBeVisible();
  await expect(page.getByText(/hodan/i)).toHaveCount(0);

  // Another owner cannot see any of it.
  const other = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await other.goto("/register");
  await other.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await other.getByLabel("Password").fill("a long test password");
  await other.getByRole("button", { name: "Create account" }).click();
  await expect(other.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  for (const path of ["orders", "orders/1", "customers", "customers/2", "stock", "overview"]) expect((await other.goto(`${store}/${path}`))!.status()).toBe(404);
});
