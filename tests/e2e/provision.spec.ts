import { expect, test, type Page } from "@playwright/test";
import { problems, watchPolicy } from "./check";
import { approveAll } from "./steps";

const frame = (page: Page) => page.frameLocator('iframe[title="Your store"]');

/** The look of the store's main color, as its own page shows it. */
const color = (page: Page) =>
  frame(page).locator("html").evaluate((html) => getComputedStyle(html).getPropertyValue("--primary"));

async function seeStore(page: Page, brand: string, product: string) {
  // It is built twice: once to check it, and once to show it.
  await expect(frame(page).getByRole("link", { name: brand }).first()).toBeVisible({ timeout: 150_000 });
  await frame(page).getByRole("link", { name: "Shop all" }).first().click();
  await expect(frame(page).getByRole("heading", { name: "All products" })).toBeVisible();
  await expect(frame(page).getByRole("link", { name: product }).first()).toBeVisible({ timeout: 20_000 });
}

test("two owners create stores that only they can see", async ({ page, browser }) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  const headers = (await page.goto("/sign-in"))!.headers();
  expect(headers["strict-transport-security"]).toBe("max-age=31536000");
  // Our own pages, and the frame with a preview. No other website may be shown or run.
  expect(headers["content-security-policy"]).toContain("default-src 'self'");
  expect(headers["content-security-policy"]).toContain("frame-src http://*.preview.localhost:8101;");
  expect(headers["content-security-policy"]).toContain("frame-ancestors 'none'");
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");

  // Stopping halfway loses nothing, and trying again makes one store.
  await expect(page.getByText(/^AI also makes up to \d+ pictures: for your main page/)).toBeVisible();
  await page.getByRole("button", { name: "Create my store" }).click();
  const work = (state: string) => page.locator(`.progress [data-status="${state}"]`);
  await expect(work("running").filter({ hasText: "Building it and opening its pages." })).toContainText("Working", { timeout: 30_000 });
  await expect(work("done").first()).toContainText("Done");
  await expect(work("later")).toContainText(["Saving it"]);
  await page.getByRole("button", { name: "Cancel this work" }).click();
  await expect(page.getByText("Cancelled. Nothing was lost.")).toBeVisible();
  await page.getByRole("button", { name: "Create my store" }).click();
  await seeStore(page, "Bee & Co", "Morning candle");
  await expect(page.getByText("Only you can see this.")).toBeVisible();
  // It has its pictures from the beginning, and says who made them. The big one is on the home page.
  await frame(page).getByRole("link", { name: "Bee & Co" }).first().click();
  await expect(frame(page).locator(".hero img")).toBeVisible();
  await expect(page.getByText("AI made the pictures. They can be wrong")).toBeVisible();
  await expect(page.getByText("still show a placeholder")).toHaveCount(0);
  await page.screenshot({ path: "test-results/preview.png", fullPage: true });

  const other = await browser.newContext({ baseURL: "http://localhost:3100" });
  const second = await other.newPage();
  second.setDefaultTimeout(15_000);
  await approveAll(second, "Night Wax", "#7a1f4b", "Midnight candle");
  await second.getByRole("button", { name: "Create my store" }).click();
  await seeStore(second, "Night Wax", "Midnight candle");

  // One shared storefront, two looks, and nothing of the other store.
  expect(await color(page)).toBe("#1f5c4a");
  expect(await color(second)).toBe("#7a1f4b");
  await expect(frame(page).getByText("Midnight candle")).toHaveCount(0);
  await expect(frame(second).getByText("Morning candle")).toHaveCount(0);

  // The first owner's page and preview are closed to the second owner, and to a visitor.
  const preview = page.frames().find((one) => one.url().includes("preview.localhost"));
  const address = new URL(preview!.url()).origin;
  const visitor = await (await browser.newContext()).newPage();
  for (const stranger of [second, visitor]) {
    const answer = await stranger.goto(address);
    expect(answer!.status()).toBe(403);
    await expect(stranger.getByRole("heading", { name: "This preview is private" })).toBeVisible();
  }
  expect((await second.goto(page.url()))!.status()).toBe(404);

  // Our own rules stopped nothing that we need. What the store tries next is stopped by its own.
  expect(problems).toEqual([]);

  // The store's code runs apart from the workspace: it can read neither the page nor the account.
  const reached = await preview!.evaluate(async () => {
    const account = await fetch("http://localhost:3100/api/v1/auth/me", { credentials: "include" })
      .then(() => "read", () => "blocked");
    let parent = "blocked";
    try {
      parent = window.parent.document.title;
    } catch {}
    return { account, parent, cookies: document.cookie };
  });
  expect(reached).toEqual({ account: "blocked", parent: "blocked", cookies: "" });

  // Every screen size fits, and opening it again works.
  await page.getByRole("button", { name: "Phone" }).click();
  await expect(page.getByRole("button", { name: "Phone" })).toHaveAttribute("aria-pressed", "true");
  const width = () => page.locator(".store-frame").evaluate((one) => (one as HTMLElement).offsetWidth) // a larger one is shown smaller, as a whole;
  await expect.poll(width).toBe(390);
  await page.getByRole("button", { name: "Tablet" }).click();
  await expect.poll(width).toBe(820);
  await page.getByRole("button", { name: "Open again" }).click();
  await expect(frame(page).getByRole("link", { name: "Bee & Co" }).first()).toBeVisible({ timeout: 60_000 });
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra).toBe(0);
  }

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/sign-in|\/$/);
  expect((await page.goto(address))!.status()).toBe(403);
});
