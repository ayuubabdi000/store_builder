/** The price on each AI button, and what becomes of it (008, Stories 1 and 3). */

import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { check, problems, sayYes } from "./check";
import { asOperator } from "./operator";
import { settings } from "./playwright.config";
import { planned, approveAll, openStep, sayWho, submitBrief } from "./steps";

const credits = (...what: string[]) =>
  execFileSync("uv", ["run", "--directory", "../../apps/api", "python", "-m", "tests.credits_on", ...what], {
    env: { ...process.env, ...settings },
  });

test.beforeEach(() => void problems.splice(0));
test.afterAll(() => void credits("off"));

test("an owner sees each price before pressing, and every change afterwards", async ({ page }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await submitBrief(page);
  // Before credits begin, no button has a price.
  await expect(page.getByRole("button", { name: "Create my business plan" })).toHaveText("Create my business plan");
  credits("on", "30");
  await page.reload();
  const plan = page.getByRole("button", { name: "Create my business plan" });
  await expect(plan).toContainText("15 credits, 30 left");
  await check(page, "credits-plan");
  await plan.click();
  await planned(page);
  await page.getByRole("button", { name: "Confirm this plan" }).click();
  await expect(page.getByRole("heading", { name: "Name and words" })).toBeVisible();

  const brand = page.getByRole("button", { name: "Suggest a new brand" });
  await expect(brand).toContainText("3 credits, 15 left");
  await check(page, "credits-brand");
  await brand.click();
  await expect(brand).toContainText("3 credits, 12 left");

  // The price changes while the page is open: nothing begins before the owner has seen the new one.
  credits("price", "create_brand", "4");
  await brand.click();
  await expect(page.getByText("This costs something else now. Nothing was started.")).toBeVisible();
  await expect(brand).toContainText("4 credits, 12 left");
  await brand.click();
  await expect(brand).toContainText("4 credits, 8 left");

  await openStep(page, "Products");
  await expect(page.getByRole("button", { name: "Suggest other products" })).toContainText("12 credits, 8 left");
  await page.getByRole("button", { name: "Suggest other products" }).click();
  await expect(page.getByText("This costs 12 credits, and you have 8.")).toBeVisible();
  await expect(page.getByText("4 more are needed.")).toBeVisible();
  await check(page, "credits-too-few");

  await openStep(page, "Pictures");
  await expect(page.getByRole("button", { name: "Create all missing pictures" })).toContainText(/\d+ credits, 8 left/);
  await page.getByRole("button", { name: "Open Main picture" }).click();
  await page.getByRole("button", { name: "Create a new picture" }).click();
  await expect(page.getByRole("button", { name: "Change this picture" })).toContainText("1 credit, 7 left");
  await check(page, "credits-picture");

  // The note, and the list.
  await expect(page.getByText("7 credits are left this month.")).toBeVisible();
  await page.goto("/account");
  await page.getByRole("main").getByRole("link", { name: "See your credits" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Your credits" })).toBeVisible();
  const changes = page.getByRole("region", { name: "All changes" });
  await expect(changes.getByRole("listitem")).toHaveCount(5);
  await expect(changes.getByRole("listitem").first()).toContainText("−1 AI work: A new picture");
  await expect(changes.getByRole("listitem").first()).toContainText("in Example Store, charged, 7 left");
  await expect(changes.getByRole("listitem").last()).toContainText("+30 New month");
  await check(page, "credits-list");
  await page.context().addCookies([{ name: "language", value: "so", url: "http://localhost:3100" }]);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Dhibcahaaga" })).toBeVisible();
  await check(page, "credits-list-so");
  expect(problems).toEqual([]);
});

test("without a plan, everything by hand works, and the rest leads to the plans", async ({ page }) => {
  test.setTimeout(420_000);
  page.setDefaultTimeout(15_000);
  // A store from before, which is ready to be published.
  credits("off");
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.getByRole("main").getByRole("button", { name: "Publish" })).toBeVisible({ timeout: 150_000 });
  await page.goto(`${page.url().replace(/\/preview$/, "")}/deploy`);
  await sayWho(page);
  credits("day");
  await page.reload();
  const publish = page.getByRole("button", { name: "Publish this version" });
  await expect(publish).toContainText("needs a plan");
  await check(page, "no-plan-publish");
  await publish.click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await page.waitForURL(/account\/plan/); // and after paying, it leads back
  await expect(page.getByText("Choose a plan, and you can put it online.")).toBeVisible();
  await expect(page.getByText("You have no plan. You can prepare your store and add products by hand.")).toBeVisible();
  await check(page, "no-plan");

  // Somebody new.
  await page.context().clearCookies();
  await submitBrief(page);
  const plan = page.getByRole("button", { name: "Create my business plan" });
  await expect(plan).toContainText("15 credits, needs a plan");
  const store = page.url().replace(/\/brief$/, "");
  await plan.click();
  await expect(page.getByRole("heading", { name: "Your idea is waiting" })).toBeVisible();
  await expect(page.getByText("Your idea is saved. Choose a plan, and the AI begins.")).toBeVisible();
  await check(page, "no-plan-button");
  await page.goto(`${store}/generate`);
  await openStep(page, "Products");
  await expect(page.getByText("to let the AI find products. You can add your own now.")).toBeVisible();
  await page.getByRole("button", { name: "Add a product" }).click();
  await page.getByLabel("Name", { exact: true }).fill("My own candle");
  await page.getByLabel("Description").fill("Made at home.");
  await expect(page.getByLabel("Category")).toHaveValue("Candles"); // from the business idea
  await page.getByLabel("Price (USD)").fill("12");
  await page.getByRole("button", { name: "Save product" }).click();
  await expect(page.locator(".product", { hasText: "My own candle" })).toBeVisible();
  await check(page, "no-plan-products");
  expect(problems).toEqual([]);
});

test("an owner buys more credits, by hand and with a coin", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await submitBrief(page);
  credits("on", "5");
  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await asOperator(boss);
  await boss.goto("/operator/plans");
  const extra = boss.getByRole("region", { name: "Extra credits" });
  await expect(extra.getByText("You sell none.")).toBeVisible();
  await extra.locator("details").first().evaluate((one: HTMLDetailsElement) => void (one.open = true));
  await extra.getByRole("button", { name: "Sell them" }).click();
  await expect(extra.getByText("You sell 500 credits for $5.")).toBeVisible();
  const how = boss.getByRole("region", { name: "Whom owners pay" });
  await how.getByLabel("How to pay you").fill("Mobile money 0000, to Boss");
  await how.getByRole("button", { name: "Save" }).click();
  await check(boss, "operator-extra-credits");

  await page.goto("/account/credits");
  await expect(page.getByText("5 credits are left.")).toBeVisible();
  await page.getByRole("button", { name: "Buy 500 credits" }).click();
  await page.getByRole("radio", { name: "By hand, and we confirm it" }).check();
  await expect(page.getByText("Mobile money 0000, to Boss")).toBeVisible();
  await check(page, "buy-credits");
  await page.getByLabel("The number of your payment").fill("TX-55555");
  await page.getByRole("button", { name: "I have paid" }).click();
  await expect(page.getByText("We are checking your payment for “500 credits”.")).toBeVisible();

  // Meanwhile with a coin, which needs nobody.
  await page.getByRole("button", { name: "Buy 500 credits" }).click();
  await page.getByRole("radio", { name: "Now, with USDT on the network Tron (TRC-20)" }).check();
  await expect(page.getByText("your credits arrive by themselves")).toBeVisible();
  await page.getByRole("button", { name: "Go to the payment page" }).click();
  await page.getByRole("button", { name: "Pay", exact: true }).click();
  await expect(page).toHaveURL(/\/account\/credits$/);
  await expect(page.getByText("505 credits are left.")).toBeVisible({ timeout: 30_000 });

  await boss.reload();
  const asked = boss.getByRole("region", { name: "Payments to check" });
  await expect(asked.getByText("$5 for “500 credits”")).toBeVisible();
  await check(boss, "operator-credit-payment");
  await sayYes(boss);
  await asked.getByRole("button", { name: "Yes, it has arrived" }).click();
  await expect(asked.getByText("None.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("1005 credits are left.")).toBeVisible();
  await expect(page.getByRole("region", { name: "All changes" }).getByRole("listitem")).toHaveCount(3);
  await check(page, "credits-bought");
  expect(problems).toEqual([]);
});

test("the operator changes prices and gives credits, and the owner reads it", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await submitBrief(page);
  credits("on", "100");
  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await asOperator(boss);
  await boss.goto("/operator/earnings");
  const prices = boss.getByRole("region", { name: "Your prices, in credits" });
  await prices.locator("details").first().evaluate((one: HTMLDetailsElement) => void (one.open = true));
  await prices.getByLabel("Design change").fill("x");
  await expect(prices.getByText("A whole number from 0 to 1000.")).toBeVisible();
  await expect(prices.getByRole("button", { name: "Save my prices" })).toBeDisabled();
  await prices.getByLabel("Design change").fill("20");
  await expect(prices.getByText("Brings in $0.20.")).toBeVisible();
  let asked = "";
  await sayYes(boss, (question) => void (asked = question));
  await prices.getByRole("button", { name: "Save my prices" }).click();
  await expect(prices.getByText("New prices begin on")).toBeVisible();
  expect(asked).toContain("Design change: 12 becomes 20, which brings in $0.20");
  await expect(prices.getByText("Now it is 12.")).toBeVisible();
  await check(boss, "operator-prices");

  await page.goto("/account/credits");
  await expect(page.getByText("Some AI work costs more from").first()).toBeVisible();
  await expect(page.getByRole("row", { name: "Changing the look 12 soon 20" })).toBeVisible();

  // The newest account is this owner.
  await boss.goto("/operator/accounts");
  await boss.getByRole("main").getByRole("link", { name: /^e2e-/ }).first().click();
  const gifts = boss.getByRole("region", { name: "Credits" });
  await expect(gifts.getByText("100 are left.")).toBeVisible();
  await gifts.getByLabel("How many credits").fill("50");
  await gifts.getByLabel("Why? (the owner reads it)").fill("Sorry for the trouble today.");
  await gifts.getByRole("button", { name: "Give these credits" }).click();
  await expect(gifts.getByText("150 are left.")).toBeVisible();
  await check(boss, "operator-gift");
  await page.reload();
  await expect(page.getByText("The reason: Sorry for the trouble today.")).toBeVisible();
  await check(page, "credits-prices");
  expect(problems).toEqual([]);
});

test("the operator announces the day, and owners read what changes", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  credits("off");
  await submitBrief(page);
  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await sayYes(boss);
  await asOperator(boss);
  await boss.goto("/operator/plans");
  const day = boss.getByRole("region", { name: "The day on which credits begin" });
  await day.getByRole("button", { name: "Announce this day" }).click();
  await expect(day.getByText("No plan with credits is offered.")).toBeVisible();
  const made = boss.getByRole("region", { name: "A new plan" });
  await made.locator("details").first().evaluate((one: HTMLDetailsElement) => void (one.open = true));
  await made.getByLabel("Name").fill("Starter");
  await made.getByLabel("Price").fill("9.99");
  await made.getByLabel("Currency").fill("USD");
  await made.getByLabel("For how many months?").fill("1");
  await made.getByLabel("Credits a month").fill("300");
  await made.getByRole("button", { name: "Offer this plan" }).click();
  await expect(boss.getByText("Starter: $9.99 for 1 month, 300 credits a month")).toBeVisible();

  await day.getByLabel("The day").fill(new Date().toISOString().slice(0, 10));
  await day.getByRole("button", { name: "Announce this day" }).click();
  await expect(day.getByText("Owners need at least 30 days to read about it.")).toBeVisible();
  const later = new Date(Date.now() + 45 * 86_400_000).toISOString().slice(0, 10);
  await day.getByLabel("The day").fill(later);
  await day.getByRole("button", { name: "Announce this day" }).click();
  await expect(day.getByText("Credits begin on")).toBeVisible();
  await check(boss, "operator-day");


  // Now everybody can read all prices, without an account.
  const somebody = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await somebody.goto("/");
  await somebody.getByRole("link", { name: "Prices" }).click();
  await expect(somebody.getByRole("heading", { level: 1, name: "Prices" })).toBeVisible();
  await expect(somebody.getByRole("listitem").filter({ hasText: "Starter" })).toContainText("$9.99 for 1 month");
  await expect(somebody.getByRole("row", { name: "Changing the look 12" })).toBeVisible();
  await expect(somebody.getByText("There is no free trial.")).toBeVisible();
  await check(somebody, "open-prices");

  await page.reload();
  await expect(page.getByText("AI work and publishing need a plan.")).toBeVisible();
  await page.getByRole("link", { name: "See what changes" }).click();
  await expect(page.getByRole("heading", { name: /^What changes on/ })).toBeVisible();
  await expect(page.getByText("300 credits a month for AI work", { exact: true })).toBeVisible();
  await check(page, "what-changes");
  await page.context().addCookies([{ name: "language", value: "so", url: "http://localhost:3100" }]);
  await page.reload();
  await check(page, "what-changes-so");

  // Other tests expect that nothing is offered.
  await boss.getByText("Starter: $9.99 for 1 month").click();
  await boss.getByRole("button", { name: "Do not offer it any more" }).last().click();
  await expect(boss.getByText("300 credits a month (not offered any more)")).toBeVisible();
  await day.getByRole("button", { name: "Stop it" }).click();
  await expect(day.getByText("No day is chosen, so everything stays as it is.")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: /^Waxa isbeddelaya/ })).toBeHidden();
  expect((await somebody.goto("/prices"))?.status()).toBe(404);
  expect(problems.filter((one) => !one.includes("404"))).toEqual([]);
});
