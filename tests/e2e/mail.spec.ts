import { expect, test, type Page } from "@playwright/test";
import { check, problems, watchPolicy } from "./check";
import { letters, newestLink } from "./letters";
import { confirmAddress } from "./steps";

const PASSWORD = "a long test password";

/** Somebody who sells already, with a confirmed address and a store that is only begun. */
async function begin(page: Page, name: string) {
  const email = `e2e-${crypto.randomUUID()}@example.com`;
  await page.goto("/");
  await page.getByRole("button", { name: "Begin with my shop" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL(/own\/business/);
  const store = page.url().replace(/\/own\/business$/, "");
  await confirmAddress(page, email);
  await page.goto(`${store}/own/business`);
  await page.getByLabel("Name of your business").fill(name);
  await page.getByLabel("What do you sell?").fill("Dresses and bags");
  await page.getByLabel("WhatsApp or phone").fill("+252 61 2345678");
  await page.getByRole("button", { name: "Next: your products" }).click();
  await page.waitForURL(/own\/products/);
  return { email, store };
}

test("an owner deletes a store at once, only with the link and the last button", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  problems.length = 0;
  watchPolicy(page);
  await page.setViewportSize({ width: 390, height: 800 });
  const { email, store } = await begin(page, "Hodan Fashion");

  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Delete this store…" }).click();
  await expect(page.getByRole("radio", { name: /^In 14 days/ })).toBeChecked();
  await page.getByRole("radio", { name: /^Now, for good/ }).check();
  await check(page, "Delete now");
  await page.getByLabel(/^Type the name of the store/).fill("Hodan Fashion");
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Send me the email" }).click();
  await expect(page.getByText("Nothing has changed until then.")).toBeVisible();

  // Two links came before: for the address, and maybe a second one. The newest is for deleting.
  await expect.poll(() => letters(email).filter((one) => one.subject === "Delete a store for good?").length, { timeout: 15_000 }).toBe(1);
  const link = await newestLink(email);
  const visitor = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await visitor.goto(link);
  await expect(visitor.getByRole("heading", { name: "Sign in first" })).toBeVisible();
  await expect(visitor.getByText("Hodan")).toHaveCount(0);

  await page.goto(link);
  await expect(page.getByRole("heading", { name: "Delete “Hodan Fashion” for good?" })).toBeVisible();
  await check(page, "The last page before deleting");
  await page.goto("/workspaces");
  await expect(page.locator(".stores > li")).toHaveCount(1); // opening the link has deleted nothing
  await page.goto(link);
  await page.getByRole("button", { name: "Yes, delete it for good" }).click();
  await expect(page.getByRole("heading", { name: "Your store is being deleted" })).toBeFocused();
  await expect(async () => {
    expect((await page.request.get(`/api/v1${new URL(store).pathname}`)).status()).toBe(404);
  }).toPass({ timeout: 90_000 });
  await expect.poll(() => letters(email).at(-1)?.subject, { timeout: 60_000 }).toBe("Your store is deleted for good");
  await page.goto(link);
  await expect(page.getByRole("heading", { name: "This link does not work any more" })).toBeVisible();
  expect(problems, problems.join("\n")).toEqual([]);
});

test("an owner chooses which emails come, and a wrong link for leaving says so", async ({ page }) => {
  test.setTimeout(120_000);
  page.setDefaultTimeout(15_000);
  problems.length = 0;
  watchPolicy(page);
  const { store } = await begin(page, "Asha Bags");
  await page.goto(`${store}/emails`);
  await expect(page.getByRole("checkbox", { name: /^New orders/ })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: /^Your week/ })).not.toBeChecked();
  await expect(page.getByRole("heading", { name: "Your newsletter" })).toHaveCount(0); // locked
  await check(page, "Your emails");
  await page.getByRole("checkbox", { name: /^Your week/ }).check();
  await expect(page.getByText("Saved: Your week, on.")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("checkbox", { name: /^Your week/ })).toBeChecked();
  expect((await page.goto(`${store}/newsletters`))!.status()).toBe(404);

  await page.goto(`/emails/stop#${"0".repeat(32)}.week`);
  await expect(page.getByText("Do you want no more emails about its week?")).toBeVisible();
  await check(page, "No more emails");
  await page.getByRole("button", { name: "Yes, no more of them" }).click();
  await expect(page.getByText(/^This link does not work any more\./)).toBeVisible();
  expect(problems, problems.join("\n")).toEqual([]);
});
