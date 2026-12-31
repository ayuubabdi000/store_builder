/** From one text to a link that anybody can open: how much an owner types and presses (009, NFR-801). */

import { execFileSync } from "node:child_process";
import { devices, expect, test, type Locator } from "@playwright/test";
import { check, problems, watchPolicy } from "./check";
import { settings } from "./playwright.config";

const BUILDING = 300_000;
const credits = (...what: string[]) =>
  execFileSync("uv", ["run", "--directory", "../../apps/api", "python", "-m", "tests.credits_on", ...what], {
    env: { ...process.env, ...settings },
  });

test.beforeEach(() => void problems.splice(0));
test.afterAll(() => void credits("off"));

test("one text, a few buttons, and the store has a link", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  const typed: string[] = [], pressed: string[] = [], followed: string[] = [];
  const type = async (field: Locator, text: string) => (typed.push(text), field.fill(text));
  const press = async (name: string | RegExp, wait = 15_000) => (pressed.push(String(name)), page.getByRole("button", { name }).click({ timeout: wait }));
  const follow = async (link: Locator, wait = 15_000) => (followed.push(String(link)), link.click({ timeout: wait }));

  // A new account. Its address is never confirmed, because a paid plan counts instead.
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  // The rule counts from the description on. The question before it is one more press for everybody.
  await page.getByRole("button", { name: /^I have an idea/ }).click();
  const idea = page.getByLabel("Describe your store idea");
  await expect(idea).toBeVisible();
  credits("on", "100");

  await type(idea, "I sell handmade candles for families in Mogadishu");
  await press("Create store");
  await press(/^Create my business plan/);
  await expect(page.getByLabel("Market")).toHaveValue("Somalia");
  await press("Confirm this plan");
  await press("Approve this brand");
  await expect(page.getByText("Your brand is approved.")).toBeVisible();
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download as PDF" }).click()]);
  expect(download.suggestedFilename()).toBe("brand.pdf");
  await check(page, "one-text-brand");
  await follow(page.getByRole("main").getByRole("link", { name: /products/i }).first());
  await press(/^Approve \d+ products$/);
  await follow(page.getByRole("link", { name: "create your store" }));
  await expect(page.getByRole("button", { name: /^Create my store/ })).toContainText(/\d\d credits/);
  await check(page, "one-text-ready");
  await press(/^Create my store/);
  await expect(page.getByRole("main").getByRole("button", { name: /^Publish/ })).toBeVisible({ timeout: BUILDING });
  await expect(page.getByText(/Shoppers then also see who is behind it:/)).toBeVisible();
  await check(page, "one-text-publish");
  // One question before everybody can see it, and the link appears on the same page.
  await press(/^Publish/);
  await check(page, "one-text-question");
  await press(/^Yes, make it public/);
  const link = page.getByRole("link", { name: "Open my store" });
  await expect(link).toBeVisible({ timeout: BUILDING });
  await expect(page.getByRole("button", { name: "Copy the link" })).toBeVisible();
  await check(page, "one-text-link");

  console.log(`typed ${typed.length}, pressed ${pressed.length}, links followed ${followed.length}`);
  expect(typed.length).toBe(1);
  expect(pressed.length).toBeLessThanOrEqual(8);

  // On a phone, with pictures and without a gray box.
  const shopper = await (await browser.newContext({ ...devices["Pixel 7"] })).newPage();
  await shopper.goto((await link.getAttribute("href"))!);
  await expect(shopper.locator(".hero img")).toBeVisible();
  await shopper.goto(`${(await link.getAttribute("href"))!.replace(/\/$/, "")}/products`);
  await expect(shopper.locator("main img").first()).toBeVisible();
  expect(problems, problems.join("\n")).toEqual([]);
});
