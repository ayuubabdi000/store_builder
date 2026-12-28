/** A published store that takes real orders, and a shopper with a small phone. All names are invented. */

import { execFileSync } from "node:child_process";
import { expect, type Browser, type Page } from "@playwright/test";
import { watchPolicy } from "./check";
import { press } from "./keyboard";
import { settings } from "./playwright.config";
import { approveAll } from "./steps";

export const PASSWORD = "a long test password";

/** The operator's yes. The real way needs approved terms, and selling.spec.ts checks that. */
export const allowRealOrders = (...what: string[]) =>
  execFileSync("uv", ["run", "--directory", "../../apps/api", "python", "-m", "tests.allow_real_orders", ...what], {
    env: { ...process.env, ...settings },
  });

/** Returns the address of the store in the workspace, and the one for shoppers. */
export async function openRealStore(page: Page) {
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  const api = `/api/v1${new URL(store).pathname}`;
  const save = async (path: string, data: unknown) => {
    const saved = await page.request.put(`http://localhost:3100${api}${path}`, { data, headers: { Origin: "http://localhost:3100" } });
    expect(saved.status(), await saved.text()).toBe(200);
  };
  // The pages for this are in selling.spec.ts.
  await save("/contact", { name: "Asha Ali", email: "asha@example.com", phone: "+252 61 2345678", whatsapp: true });
  await save("/selling", {
    areas: [{ name: "Hodan", price_minor: 150, time: "1 day" }, { name: "Karaan", price_minor: 0, time: "" }],
    collect: { on: true, place: "Bakara market", time: "9 to 17" },
    returns: "Bring it back unused, with its box.",
    return_days: 14,
    pay_hours: 48,
    revision: 0,
  });
  await save("/selling/methods", {
    methods: [
      { kind: "mobile", service: "EVC Plus", number: "061 234 5678", name: "Asha Ali", on: true },
      { kind: "cash", highest_minor: 100_000, on: true },
    ],
    password: PASSWORD,
    revision: 1,
  });
  allowRealOrders();
  await page.reload();
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.frameLocator('iframe[title="Your store"]').getByRole("link", { name: "Cart", exact: true })).toBeVisible({ timeout: 200_000 });
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: 200_000 });
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;
  return { store, address, api };
}

export async function shopAt(browser: Browser, address: string) {
  const shopper = await (await browser.newContext({ viewport: { width: 360, height: 740 } })).newPage();
  shopper.setDefaultTimeout(15_000);
  watchPolicy(shopper);
  const button = (name: string | RegExp) => shopper.getByRole("button", { name });
  const buy = async () => {
    await shopper.goto(`${address}/products`);
    await shopper.getByRole("link", { name: "Morning candle" }).click();
    await expect(shopper.getByRole("heading", { level: 1, name: "Morning candle" })).toBeVisible();
    await press(shopper, button("Add to cart"));
    await expect(shopper.getByText("Added to your cart.")).toBeVisible();
    await shopper.goto(`${address}/cart`);
    await press(shopper, shopper.getByRole("link", { name: "Go to checkout" }));
    await expect(shopper.getByRole("heading", { level: 1, name: "Where should it go?" })).toBeVisible();
  };
  /** From the product to the page of a new order, which is collected. */
  const order = async (way: string | RegExp) => {
    await buy();
    await shopper.getByLabel(/^Name/).fill("Amina Yusuf");
    await shopper.getByLabel(/^Phone/).fill("+252 61 7654321");
    await shopper.getByRole("radio", { name: /^Collect it yourself/ }).check();
    await shopper.getByRole("radio", { name: way }).check();
    await button("See the full price").click();
    await button(/^Order for/).click();
    await expect(shopper.getByLabel("Address of this page, for copying")).toHaveValue(shopper.url());
  };
  return { shopper, button, buy, order };
}
