import { stat } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import { approveAll, sayWho } from "./steps";

const BUILDING = 200_000;
const PASSWORD = "a long test password";

async function looksRight(page: Page, name: string) {
  for (const width of [1440, 768, 360]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra, `${name} at ${width} pixels`).toBe(0);
    if (width !== 768) await page.screenshot({ path: `test-results/${name}-${width}.png`, fullPage: true });
  }
  await page.setViewportSize({ width: 1280, height: 800 });
}

test("an owner takes a store offline, takes their data along, and leaves", async ({ page, browser }) => {
  test.setTimeout(600_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  await page.getByRole("button", { name: "Create my store" }).click();
  // Two stores that are built at once would take much longer.
  const preview = page.frameLocator('iframe[title="Your store"]');
  await expect(preview.getByRole("heading", { level: 1 })).toBeVisible({ timeout: BUILDING });
  await page.goto(`${store}/deploy`);
  await sayWho(page);
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: BUILDING });
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;
  // The link, to copy and to send.
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copy the link" }).click();
  await expect(page.getByText("Copied. You can paste it anywhere.")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(address);
  const chat = await page.getByRole("link", { name: "Share with WhatsApp" }).getAttribute("href");
  expect(new URL(chat!).searchParams.get("text")).toBe(`Bee & Co: ${address}`);
  const shopper = await (await browser.newContext()).newPage();
  shopper.setDefaultTimeout(15_000);
  await shopper.goto(address);
  await expect(shopper.getByRole("heading", { level: 1 })).toBeVisible();
  await looksRight(page, "publish-online");

  // Offline, after one question.
  await page.getByRole("button", { name: "Take offline…" }).click();
  await expect(page.getByRole("button", { name: "Yes, take it offline" })).toBeFocused();
  await page.getByRole("button", { name: "Leave it online" }).click();
  await page.getByRole("button", { name: "Take offline…" }).click();
  await page.getByRole("button", { name: "Yes, take it offline" }).click();
  await expect(page.getByRole("heading", { name: "Your store is offline" })).toBeVisible();
  await looksRight(page, "publish-offline");
  await shopper.goto(address);
  await expect(shopper.getByRole("heading", { name: "This store is closed" })).toBeVisible();
  await expect(shopper.locator("body")).not.toContainText("Bee");
  await page.goto("/workspaces");
  await expect(page.locator(".stores")).toContainText("Offline");

  // And back, at the same address.
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Put it back online" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible();
  await expect(async () => {
    await shopper.goto(address);
    await expect(shopper.getByText("This is a test store.").first()).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: BUILDING });

  // Deleting needs the name and the password.
  await page.getByRole("button", { name: "Delete this store…" }).click();
  await looksRight(page, "publish-delete");
  const name = page.getByLabel("Type the name of the store: Bee & Co");
  await name.fill("Something else");
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Delete this store", exact: true }).click();
  await expect(page.getByText("That is not the name of this store.")).toBeVisible();
  await name.fill("bee & co");
  await page.getByLabel("Your password").fill("not the right one");
  await page.getByRole("button", { name: "Delete this store", exact: true }).click();
  await expect(page.getByText("That is not your password.")).toBeVisible();
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Delete this store", exact: true }).click();
  await expect(page.getByRole("heading", { name: /^This store will be deleted on/ })).toBeVisible();
  await looksRight(page, "publish-deleting");
  await shopper.goto(address);
  await expect(shopper.getByRole("heading", { name: "This store is closed" })).toBeVisible();
  await page.goto("/workspaces");
  await expect(page.locator(".stores")).toContainText("Deleted on");

  // Changing one's mind. The store stays offline until its owner decides.
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Keep my store" }).click();
  await expect(page.getByRole("heading", { name: "Your store is offline" })).toBeVisible();

  // Everything in one file.
  await page.getByRole("link", { name: /^Your account/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Your account" })).toBeVisible();
  await looksRight(page, "account");
  await page.getByRole("button", { name: "Download my data…" }).click();
  await page.getByLabel("Your password").fill(PASSWORD);
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download", exact: true }).click(),
  ]);
  expect(file.suggestedFilename()).toBe("store-builder-data.zip");
  expect((await stat(await file.path())).size).toBeGreaterThan(2_000);
  await expect(page.getByText("Your file is ready.")).toBeVisible();

  // Leaving, and staying after all.
  await page.getByRole("button", { name: "Delete my account…" }).click();
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Delete my account", exact: true }).click();
  await expect(page.getByRole("heading", { name: /^Your account will be deleted on/ })).toBeVisible();
  await looksRight(page, "account-deleting");
  await page.getByRole("button", { name: "Keep my account" }).click();
  await expect(page.getByRole("heading", { name: "Delete your account" })).toBeVisible();
});
