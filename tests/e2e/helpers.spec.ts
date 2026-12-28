/** Inviting a helper, what they see, and removing them (specs/006-complete-product, Story 9). */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { approveAll } from "./steps";

test.beforeEach(() => void problems.splice(0));

const PASSWORD = "a long test password";

test("a helper for products joins, sees only that, and loses it again", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  const email = `helper-${crypto.randomUUID().slice(0, 8)}@example.com`;
  await page.goto(`${store}/helpers`);
  await page.getByRole("button", { name: "Invite somebody…" }).click();
  await page.getByLabel("Email address of the person").fill(email);
  await page.getByLabel("Orders", { exact: true }).uncheck();
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Make an invitation" }).click();
  await expect(page.getByText("Choose at least one thing that this person may do.")).toBeVisible();
  await page.getByLabel("Products and stock", { exact: true }).check();
  await page.getByLabel("Your password").fill(PASSWORD);
  await check(page, "Helpers: invite");
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Make an invitation" }).click();
  const link = (await page.getByRole("region", { name: "Send this link to your helper" }).locator("strong").textContent())!;
  expect(link).toMatch(/\/helper#.{40,}/);
  await check(page, "Helpers: the link");

  const helper = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  helper.setDefaultTimeout(15_000);
  await helper.goto(link);
  await expect(helper.getByRole("heading", { level: 1, name: "Help in the store “Candle shop”" })).toBeVisible();
  await check(helper, "Invitation to help");
  await helper.getByLabel("Password").fill("short");
  await helper.getByRole("button", { name: "Make my account and help" }).click();
  await expect(helper.getByText("Use between 12 and 128 characters.")).toBeVisible();
  await helper.getByLabel("Password").fill(PASSWORD);
  await helper.getByRole("button", { name: "Make my account and help" }).click();
  await expect(helper.getByRole("heading", { level: 1, name: "Products" })).toBeVisible();

  // A short menu, and nothing that costs the owner something.
  const menu = helper.getByRole("navigation", { name: "Admin" }).first();
  await expect(menu.getByRole("link")).toHaveText([/^Stock/, /^Products/, /^Pictures/]);
  await expect(helper.getByRole("button", { name: /^Lower the price/ })).toHaveCount(0);
  await expect(helper.getByRole("button", { name: "Suggest other products" })).toHaveCount(0);
  await check(helper, "Products of a helper");
  await helper.getByRole("button", { name: "Edit Morning candle" }).click();
  await helper.getByLabel(/^Price/).fill("21");
  await helper.getByRole("button", { name: "Save product" }).click();
  await expect(helper.getByText(/^Changed by you/)).toBeVisible();
  for (const closed of ["orders", "selling", "helpers", "deploy", "discounts", "overview", "brand"]) {
    const answer = await helper.goto(`${store}/${closed}`);
    expect(answer!.status(), closed).toBe(404);
  }
  await helper.goto("/workspaces");
  await expect(helper.getByText("You help here")).toBeVisible();
  await helper.goto(`${store}/images`);
  await expect(helper.getByRole("heading", { name: "Pictures", level: 1 })).toBeVisible();

  // The owner sees who it was, and ends it.
  await page.goto(`${store}/products`);
  await expect(page.getByText(`Changed by ${email}`)).toBeVisible();
  await page.goto(`${store}/helpers`);
  page.once("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: `Remove ${email}` }).click();
  await expect(page.getByText(email)).toHaveCount(0);
  expect((await helper.goto(`${store}/products`))!.status()).toBe(404);
  expect(problems, problems.join("\n")).toEqual([]);
});
