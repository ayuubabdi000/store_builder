/** A code when signing in, spare codes, and the list of devices (specs/006-complete-product, Story 3). */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { codeNow, keyOf } from "./operator";

// Other tests in this run note things that they do on purpose.
test.beforeEach(() => void problems.splice(0));

const PASSWORD = "a long test password";

test("an owner protects an account with a second step, and gets in with a spare code", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  const email = `e2e-${crypto.randomUUID().slice(0, 13)}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();

  await page.goto("/account");
  const card = page.getByRole("region", { name: /^A second step when signing in/ });
  await card.getByRole("button", { name: "Switch it on…" }).click();
  await card.getByLabel("Your password").fill(PASSWORD);
  await card.getByRole("button", { name: "Continue" }).click();
  const key = (await card.locator("code").first().innerText()).replaceAll(" ", "");
  expect(key).toHaveLength(16);
  await check(page, "Account: connect the app");
  await card.getByLabel("Code from the app").fill("000000");
  await card.getByRole("button", { name: "Switch it on" }).click();
  await expect(card.getByText("That code is not right, or was used already.")).toBeVisible();
  await card.getByLabel("Code from the app").fill(codeNow(keyOf(key)));
  await card.getByRole("button", { name: "Switch it on" }).click();
  await expect(card.locator(".spare-codes li")).toHaveCount(8);
  const spare = await card.locator(".spare-codes li").allInnerTexts();
  await expect(card).toContainText("8 spare codes left");
  await check(page, "Account: spare codes");
  await card.getByRole("button", { name: "I have written them down" }).click();
  await expect(card.locator(".spare-codes")).toHaveCount(0);

  // On another device, the password alone is not enough.
  const context = await browser.newContext({ baseURL: "http://localhost:3100" });
  const other = await context.newPage();
  other.setDefaultTimeout(15_000);
  await other.goto("/sign-in");
  await other.getByLabel("Email").fill(email);
  await other.getByLabel("Password").fill(PASSWORD);
  await other.getByRole("button", { name: "Sign in" }).click();
  await expect(other.getByRole("heading", { name: "Type your code" })).toBeVisible();
  await expect(other.getByLabel("Code")).toBeFocused();
  await check(other, "Sign in: the code");
  await other.getByLabel("Code").fill("000000");
  await other.getByLabel("Code").press("Enter");
  await expect(other.getByText("That code is not right, or was used already.")).toBeVisible();
  await other.getByLabel("Code").fill(spare[0]!);
  await other.getByLabel("Code").press("Enter");
  await expect(other.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();

  // The first device sees the other one, and ends it.
  await page.reload();
  await expect(card).toContainText("7 spare codes left");
  const where = page.getByRole("region", { name: "Where you are signed in" });
  await expect(where.locator("li")).toHaveCount(2);
  await check(page, "Account: devices");
  await where.getByRole("button", { name: /^Sign out/ }).click();
  await expect(where.locator("li")).toHaveCount(1);
  await other.goto("/account");
  await expect(other).toHaveURL(/\/sign-in$/);

  await page.context().addCookies([{ name: "language", value: "so", url: "http://localhost:3100" }]);
  await page.reload();
  const somali = page.getByRole("region", { name: /^Tallaabo labaad/ });
  await expect(somali).toBeVisible();
  await check(page, "Account in Somali");
  await somali.getByRole("button", { name: "Dami…" }).click();
  await somali.getByLabel("Furahaaga sirta ah").fill(PASSWORD);
  await somali.getByLabel("Kood", { exact: true }).fill(spare[1]!);
  await somali.getByRole("button", { name: "Dami", exact: true }).click();
  await expect(somali.getByText("Way damsan tahay. Gelitaanku")).toBeVisible();
  expect(problems).toEqual([]);
});
