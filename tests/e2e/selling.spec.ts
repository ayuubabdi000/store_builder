/** An owner says how to pay and where they deliver, asks for real orders, and gets an answer (Story 5). */

import { expect, test } from "@playwright/test";
import { check, problems, sayYes, watchPolicy } from "./check";
import { asOperator } from "./operator";
import { PASSWORD } from "./real";
import { submitBrief } from "./steps";

test("an owner prepares a store for real orders, and the operator answers", async ({ page, browser }) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  await submitBrief(page);
  const store = page.url().replace(/\/[a-z]+$/, "");
  await page.goto(`${store}/selling`);
  await expect(page.getByRole("heading", { level: 1, name: "Payment and delivery" })).toBeVisible();
  const missing = page.locator("section[aria-labelledby=real] li");
  await expect(missing).toHaveCount(4); // the address is confirmed already
  await expect(page.getByRole("button", { name: "Ask for real orders" })).toBeDisabled();
  await check(page, "Selling: nothing yet");

  // How shoppers pay. What is missing is named, and the password is needed.
  await page.getByRole("button", { name: "Add a way to pay…" }).click();
  await page.getByRole("button", { name: "Save how shoppers pay" }).click();
  await expect(page.getByLabel("Name of the service")).toBeFocused();
  await expect(page.getByText("Write the number that receives the money.")).toBeVisible();
  await page.getByLabel("Name of the service").fill("EVC Plus");
  await page.getByLabel("Number that receives the money").fill("061 234 5678");
  await page.getByLabel("Name of the receiver").fill("Asha Ali");
  // The name is typed once. A number is never made up.
  await page.getByRole("button", { name: "Add a bank" }).click();
  await expect(page.getByLabel("Name of the receiver").last()).toHaveValue("Asha Ali");
  await expect(page.getByLabel("Account number")).toHaveValue("");
  await page.getByRole("button", { name: /^Remove/ }).last().click();
  await page.getByRole("button", { name: "Add cash on delivery" }).click();
  await page.getByLabel(/^The most that you want to carry/).fill("50");
  await page.getByLabel("Your password").fill("not my password");
  await check(page, "Selling: ways to pay");
  await page.getByRole("button", { name: "Save how shoppers pay" }).click();
  await expect(page.getByText("That is not your password.")).toBeVisible();
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Save how shoppers pay" }).click();
  await expect(page.getByText("061 234 5678, Asha Ali")).toBeVisible();
  await expect(page.getByText("Up to $50")).toBeVisible();
  await expect(missing).toHaveCount(3);

  // Where it goes, and what happens with returns.
  await page.getByRole("button", { name: "Change delivery and returns…" }).click();
  const area = (number: number) => page.getByRole("group", { name: `Area ${number}`, exact: true });
  await area(1).getByLabel("Name").fill("Hodan");
  await area(1).getByLabel(/^Price/).fill("one");
  await page.getByRole("button", { name: "Add an area" }).click();
  await area(2).getByLabel("Name").fill("hodan");
  await area(2).getByLabel(/^Price/).fill("0");
  await page.getByRole("button", { name: "Save delivery and returns" }).click();
  await expect(area(1).getByLabel(/^Price/)).toBeFocused();
  await expect(page.getByText("This area is there already.")).toBeVisible();
  await area(1).getByLabel(/^Price/).fill("1,50");
  await area(1).getByLabel("How long it takes").fill("1 day");
  await area(2).getByLabel("Name").fill("Karaan");
  await expect(page.locator(".selling .problem")).toHaveCount(0); // what is corrected is not red any more
  await page.getByRole("button", { name: "Add an area" }).click(); // left empty, so nothing is asked
  await page.getByLabel("Shoppers can collect it themselves").check();
  await page.getByLabel("Where?").fill("Bakara market");
  await page.getByLabel("How does a shopper give something back?").fill("Bring it back unused, with its box.");
  await check(page, "Selling: delivery");
  await page.getByRole("button", { name: "Save delivery and returns" }).click();
  await expect(page.getByText("$1.50, 1 day")).toBeVisible();
  await expect(page.getByText("Returns within 14 days")).toBeVisible();
  await expect(missing).toHaveText(["Add a phone number to your contact"]);

  await missing.getByRole("link").click();
  await page.getByLabel("Your name, or the name of your business").fill("Asha Ali");
  await page.getByLabel("Phone (only if you want)").fill("+252 61 2345678");
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByRole("button", { name: "Change contact…" })).toBeVisible();
  await page.goto(`${store}/selling`);
  await page.getByRole("button", { name: "Ask for real orders" }).click();
  await expect(page.getByText("You asked on")).toBeVisible();
  await check(page, "Selling: asked");

  // The operator reads everything, and says no with a reason.
  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await asOperator(boss);
  await check(boss, "Requests");
  await boss.getByRole("link", { name: /^Look at it and decide/ }).last().click();
  await expect(boss.getByText("061 234 5678, Asha Ali")).toBeVisible();
  await check(boss, "Request of one store");
  await sayYes(boss);
  await boss.getByRole("button", { name: "Allow real orders" }).click();
  await expect(boss.getByText("There are no terms in force yet.")).toBeVisible();
  await boss.getByLabel("Reason (the owner reads it)").fill("Please add a picture of your shop first.");
  await boss.getByRole("button", { name: "Refuse" }).click();
  await expect(boss.getByText("You refused it.")).toBeVisible();

  await page.reload();
  await expect(page.getByText("Please add a picture of your shop first.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Ask for real orders" })).toBeEnabled();
  expect(problems, problems.join("\n")).toEqual([]);
});

test("a second store asks for nothing that the first one knows", async ({ page }) => {
  test.setTimeout(180_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  await submitBrief(page);
  const first = page.url().replace(/\/[a-z]+$/, "");
  await page.goto(`${first}/deploy`);
  await page.getByLabel("Your name, or the name of your business").fill("Bee Keeper");
  await page.getByLabel("Phone (only if you want)").fill("+252 61 2345678");
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByRole("button", { name: "Change contact…" })).toBeVisible();

  // The phone is there already. The name of a business is not the name of a person.
  await page.goto(`${first}/selling`);
  await page.getByRole("button", { name: "Add a way to pay…" }).click();
  await expect(page.getByLabel("Number that receives the money")).toHaveValue("+252612345678");
  await expect(page.getByText("Filled in from what you told us before.")).toBeVisible();
  await expect(page.getByLabel("Name of the receiver")).toHaveValue("");
  await check(page, "Selling: filled in");
  await page.getByLabel("Name of the service").fill("EVC Plus");
  await page.getByLabel("Name of the receiver").fill("Asha Ali");
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Save how shoppers pay" }).click();
  await expect(page.getByText("+252612345678, Asha Ali")).toBeVisible();

  await page.goto("/workspaces");
  await page.getByRole("button", { name: "I only have an idea" }).click();
  await page.getByLabel("Describe your store idea").fill("Handmade bags.");
  await page.getByRole("button", { name: "Create store" }).click();
  await expect(page).not.toHaveURL(/\/workspaces$/);
  const second = page.url().match(/.*\/workspaces\/[^/]+/)![0];
  expect(second).not.toBe(first);
  await page.goto(`${second}/selling`);
  await expect(page.getByText("Nothing yet. Add your mobile money number")).toBeVisible(); // nothing is saved by itself
  await page.getByRole("button", { name: "Add a way to pay…" }).click();
  await expect(page.getByLabel("Number that receives the money")).toHaveValue("+252612345678");
  await expect(page.getByLabel("Name of the receiver")).toHaveValue("Asha Ali");
  await page.goto(`${second}/deploy`);
  await expect(page.getByLabel("Phone (only if you want)")).toHaveValue("+252612345678");
  await expect(page.getByText("We filled in what you told us already.")).toBeVisible();
  await check(page, "Publish: contact filled in");
  expect(problems).toEqual([]);
});
