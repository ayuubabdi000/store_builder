/** An owner pays for a plan on an invented payment page, and it begins by itself (007). No money, and no internet. */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { asOperator } from "./operator";

test.beforeEach(() => void problems.splice(0));

test("an owner pays with a coin, and only a proven payment begins the plan", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await asOperator(boss);
  await boss.goto("/operator/plans");
  const made = boss.getByRole("region", { name: "A new plan" });
  await made.locator("details").first().evaluate((one: HTMLDetailsElement) => void (one.open = true));
  await made.getByLabel("Name").fill("Small");
  await made.getByLabel("Price").fill("9.99");
  await made.getByLabel("Currency").fill("USD");
  await made.getByLabel("For how many months?").fill("1");
  await made.getByRole("button", { name: "Offer this plan" }).click();
  await expect(boss.getByText("Small: $9.99 for 1 month")).toBeVisible();

  const email = `pays-${crypto.randomUUID().slice(0, 8)}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: /^I have an idea/ })).toBeVisible();

  const choose = async () => {
    await page.goto("/account/plan");
    await page.getByRole("radio", { name: /^Small/ }).check();
    await page.getByRole("radio", { name: "Now, with USDT on the network Tron (TRC-20)" }).check();
  };
  await choose();
  await expect(page.getByText("Send it only on the network Tron (TRC-20).")).toBeVisible();
  await check(page, "pay-with-a-coin");

  // Too late: the plan does not begin, and the operator is asked.
  await page.getByRole("button", { name: "Go to the payment page" }).click();
  await page.getByRole("button", { name: "Pay too late" }).click();
  await expect(page.getByText("it needs a look from us")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Store Builder costs you nothing now.")).toBeVisible();
  await check(page, "payment-unclear");
  await boss.goto("/operator/plans");
  const unclear = boss.getByRole("listitem").filter({ hasText: email });
  await expect(unclear.getByText("The money arrived after the time was over.")).toBeVisible();
  await check(boss, "operator-unclear-payment");
  await unclear.getByLabel("Why? (the owner reads it if you say no)").fill("Nothing is in my wallet.");
  await unclear.getByRole("button", { name: "Decide" }).click();
  await expect(unclear.getByText("you said no")).toBeVisible();

  // Now as agreed. Coming back alone begins nothing, and the worker finds out by asking.
  await choose();
  await expect(page.getByText("The reason: Nothing is in my wallet.")).toBeVisible();
  await page.getByRole("button", { name: "Go to the payment page" }).click();
  await expect(page.getByText("No money moves here.")).toBeVisible();
  await page.goto("/account/plan");
  await expect(page.getByText("Nothing has arrived yet.")).toBeVisible();
  await page.getByRole("link", { name: "Open the payment page again" }).click();
  await page.getByRole("button", { name: "Pay", exact: true }).click();
  await expect(page.getByText(/^“Small” is paid until/)).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("arrived", { exact: false }).last()).toBeVisible();
  await check(page, "plan-paid");
  expect(problems).toEqual([]);

  // For the tests after this one.
  await boss.goto("/operator/plans");
  await boss.getByText("Small: $9.99 for 1 month").click();
  await boss.getByRole("button", { name: "Do not offer it any more" }).click();
  await expect(boss.getByText("(not offered any more)")).toBeVisible();
});
