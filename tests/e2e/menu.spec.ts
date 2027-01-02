/** The menu with a store's eight steps, as described in contracts/menu-ui.md (FR-105 to FR-110). */

import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { enterAsOperator } from "./operator";
import { branded, confirmPlan, openDetails } from "./steps";

const NAMES = ["Brief", "Plan", "Brand", "Products", "Pictures", "Your store", "Change the look", "Publish"];
const menu = (page: Page) => page.getByRole("navigation", { name: "Steps" });
const step = (page: Page, name: string) => menu(page).getByRole("link", { name: new RegExp(`^${name}\\b`) });

test("the menu shows every step, leads everywhere, and follows the work", async ({ page, browser }) => {
  test.setTimeout(120_000);
  await confirmPlan(page);
  await expect(menu(page).getByRole("link")).toHaveCount(8);
  for (const [at, name] of NAMES.entries()) await expect(menu(page).getByRole("link").nth(at)).toContainText(name);

  // Each state has words, not only a sign, and the open step is marked.
  await expect(step(page, "Brief")).toHaveAccessibleName("Brief done");
  await expect(step(page, "Brand")).toHaveAccessibleName("Brand waiting for you");
  await expect(step(page, "Publish")).toHaveAccessibleName("Publish not possible yet");
  await expect(menu(page).locator('[aria-current="page"]')).toHaveText(/^Brand/);
  await expect(page.getByRole("banner")).toContainText("Step 3 of 8");

  // It changes without loading the page again.
  await page.evaluate(() => Object.assign(window, { same: true }));
  await openDetails(page);
  await page.getByLabel("Store name").fill("Bee & Co");
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.getByRole("button", { name: "Approve this brand" }).click();
  await expect(step(page, "Brand")).toHaveAccessibleName("Brand done");
  await step(page, "Products").click();
  await expect(page.getByRole("heading", { name: /^\d+ products$/ })).toBeVisible();
  await expect(page.getByRole("banner")).toContainText("Step 4 of 8");
  expect(await page.evaluate(() => "same" in window)).toBe(true);

  // Every step that is not possible yet says what to do first.
  for (const [name, first] of [
    ["Your store", "Approve your brand and products first"],
    ["Change the look", "Create your store first"],
    ["Publish", "Create your store first"],
  ] as const) {
    await step(page, name).click();
    await expect(page.getByRole("main").getByText(first)).toBeVisible();
    await expect(step(page, name)).toHaveAttribute("aria-current", "page");
    await expect(page.getByRole("heading", { level: 1, name, exact: true })).toBeVisible(); // one name for one thing
  }
  const publish = page.url();

  // The admin of a store has a menu of its own. The way to it appears once the store was published.
  await expect(page.getByRole("link", { name: /^Run your store/ })).toHaveCount(0);
  await page.goto(publish.replace(/deploy$/, "orders"));
  await expect(page.getByText("There are no orders yet.")).toBeVisible();
  await expect(menu(page)).toHaveCount(0);
  const admin = page.getByRole("navigation", { name: "Admin" });
  await expect(admin.getByRole("link")).toHaveText([/^Dashboard/, /^Orders/, /^Customers/, /^Stock/]);
  await admin.getByText("More", { exact: true }).click();
  await expect(admin.getByRole("link")).toHaveText([/^Dashboard/, /^Orders/, /^Customers/, /^Stock/, /^Discounts/, /^Receipts/, /^Reviews/, /^Helpers/, /^Your emails/, /^Payment and delivery/]);
  await admin.getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Publish your store first" })).toBeVisible();
  await expect(page.getByRole("banner").getByText(/^Step/)).toHaveCount(0);
  await page.getByRole("link", { name: "Edit your store" }).click();
  await expect(menu(page).getByRole("link")).toHaveCount(8);

  // Another store, and back.
  const stores = page.getByRole("navigation", { name: "Stores" });
  await stores.getByRole("link", { name: "All stores" }).click();
  await expect(page.getByRole("heading", { name: "Open another store" })).toBeVisible();
  await expect(menu(page)).toHaveCount(0);
  await page.getByRole("button", { name: "I only have an idea" }).click();
  await page.getByRole("button", { name: "Create store" }).click();
  await expect(page.getByRole("banner").getByText("New store")).toBeVisible();
  await expect(step(page, "Brief")).toHaveAccessibleName("Brief waiting for you");
  await stores.getByRole("link", { name: "Bee & Co" }).click();
  await expect(step(page, "Brief")).toHaveAccessibleName("Brief done");
  await expect(stores.getByRole("link", { name: "New store" })).toBeVisible();

  // On a phone, with only a keyboard.
  await page.goto(publish);
  await page.setViewportSize({ width: 360, height: 700 });
  await expect(menu(page)).toHaveCount(0);
  await expect(page.getByRole("banner")).toContainText("Publish");
  await expect(page.getByRole("banner").getByText("Step 8 of 8")).toBeVisible();
  const button = page.getByRole("button", { name: "Menu" });
  await button.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Menu" });
  await expect(menu(page).getByRole("link")).toHaveCount(8);
  for (let presses = 0; presses < 30; presses++) {
    await page.keyboard.press("Tab");
    // Between the last and the first entry, the browser itself may have the focus, but never the page behind.
    expect(await page.evaluate(() => document.activeElement === document.body || !!document.activeElement?.closest("dialog"))).toBe(true);
  }
  const low = await dialog.locator("a, button").evaluateAll((all) => all.filter((one) => one.getBoundingClientRect().height < 43.5).length);
  expect(low).toBe(0);
  const found = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(found.violations.map((one) => one.id)).toEqual([]);
  if (process.env.PICTURES) await page.screenshot({ path: `${process.env.PICTURES}/Open menu-360.png` });
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(button).toBeFocused();
  await button.click();
  await page.mouse.click(350, 400); // beside the menu
  await expect(dialog).toBeHidden();
  await button.click();
  await dialog.getByRole("button", { name: "Close" }).click();
  await button.click();
  await step(page, "Pictures").click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("heading", { name: "Pictures", level: 1 })).toBeVisible();

  // Without an answer about the steps, the page works and the menu has no marks.
  await page.setViewportSize({ width: 1440, height: 800 });
  await page.route("**/steps", (route) => route.abort());
  await step(page, "Brand").click();
  await branded(page);
  await expect(menu(page).getByText("done")).toHaveCount(0);
  await expect(menu(page).getByRole("link")).toHaveCount(8);

  // Somebody else sees neither the store nor its name.
  const other = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await other.goto("/register");
  await other.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await other.getByLabel("Password").fill("a long test password");
  await other.getByRole("button", { name: "Create account" }).click();
  await expect(other.getByRole("link", { name: "All stores" })).toBeVisible();
  await expect(other.getByText("Bee & Co")).toHaveCount(0);
  expect((await other.goto(publish))!.status()).toBe(404);
  await expect(other.getByText("Bee & Co")).toHaveCount(0);

  // The cards say how far each store is, and open it.
  await page.goto("/workspaces");
  const card = (name: string) => page.getByRole("main").or(page.getByRole("region", { name: "Your stores" })).getByRole("listitem").filter({ hasText: name });
  await expect(card("Bee & Co")).toContainText("Brief submitted");
  await expect(card("New store")).toContainText("Brief not finished");
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const cards = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
    expect(cards.violations.map((one) => one.id)).toEqual([]);
    if (process.env.PICTURES) await page.screenshot({ path: `${process.env.PICTURES}/Stores-${width}.png`, fullPage: true });
  }
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/sign-in/);
});

test("light or dark follows the device until somebody chooses, and the choice stays", async ({ browser }) => {
  test.setTimeout(90_000);
  const open = async (colorScheme: "light" | "dark") => {
    const context = await browser.newContext({ baseURL: "http://localhost:3100", colorScheme });
    return { context, page: await context.newPage() };
  };
  const isDark = (page: Page) =>
    page.evaluate(() => {
      const [red] = getComputedStyle(document.body).backgroundColor.match(/\d+/g)!.map(Number);
      return red! < 60;
    });
  const mode = (page: Page, name: "Light" | "Dark") => page.getByRole("button", { name, exact: true });

  // Before any script runs, the page is already as the device wants it.
  const still = await browser.newContext({ baseURL: "http://localhost:3100", colorScheme: "dark", javaScriptEnabled: false });
  const plain = await still.newPage();
  await plain.goto("/");
  await expect(plain.locator('meta[name="color-scheme"]')).toHaveAttribute("content", "light dark");
  await expect(plain.locator("body")).toHaveCSS("background-color", "rgb(33, 30, 27)");

  const { context, page } = await open("dark");
  await page.goto("/");
  expect(await isDark(page)).toBe(true);
  await expect(mode(page, "Dark")).toHaveAttribute("aria-pressed", "true");
  await page.emulateMedia({ colorScheme: "light" }); // the device changes, and nothing was chosen
  await expect(mode(page, "Light")).toHaveAttribute("aria-pressed", "true");
  expect(await isDark(page)).toBe(false);

  // Chosen before signing in, against the device. The server knows it before it sends the next page.
  await mode(page, "Dark").click();
  expect(await isDark(page)).toBe(true);
  expect(await (await context.request.get("/sign-in")).text()).toContain('data-theme="dark"');
  const cookie = (await context.cookies()).find((one) => one.name === "theme")!;
  expect([cookie.value, cookie.sameSite, cookie.path]).toEqual(["dark", "Lax", "/"]);
  expect(cookie.expires).toBeGreaterThan(Date.now() / 1000 + 360 * 86_400);

  // It stays while signing in, on every page, and after signing out.
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  expect(await isDark(page)).toBe(true);
  await page.setViewportSize({ width: 360, height: 700 });
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Light", exact: true }).click();
  expect(await isDark(page)).toBe(false);
  await page.getByRole("dialog").getByRole("button", { name: "Dark", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/sign-in/);
  expect(await isDark(page)).toBe(true);

  // Anything else in the cookie counts as not chosen.
  await context.addCookies([{ name: "theme", value: "<b>", url: "http://localhost:3100" }]);
  await page.reload();
  expect(await page.locator("html").getAttribute("data-theme")).toBeNull();
  expect(await isDark(page)).toBe(false);
});

test("long names, many stores, enlarged pages, and no motion", async ({ page }) => {
  test.setTimeout(90_000);
  // The operator's own account, because others may have only a few stores.
  await enterAsOperator(page);
  const long = "Handgemachtebienenwachskerzenmanufaktur".repeat(2).slice(0, 78);
  for (let i = 0; i < 14; i++) {
    const made = await page.request.post("/api/v1/workspaces", { data: { name: i ? `Store ${i}` : long }, headers: { Origin: "http://localhost:3100" } });
    expect(made.status()).toBe(201);
  }
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  await page.goto("/workspaces");
  expect(await fits()).toBe(0);
  const stores = page.getByRole("navigation", { name: "Stores" });
  await stores.getByRole("link", { name: long }).click();
  await expect(page.getByRole("banner").getByText(long)).toBeVisible();
  // The last store and the last button can still be reached.
  for (const last of [stores.getByRole("link", { name: "Store 1", exact: true }), page.getByRole("button", { name: "Sign out" })]) {
    await last.scrollIntoViewIfNeeded();
    await expect(last).toBeInViewport();
  }
  // A computer whose page is enlarged to 200% has half the room, so the menu is the one for phones.
  for (const [width, height] of [[720, 450], [360, 700], [1440, 900]] as const) {
    await page.setViewportSize({ width, height });
    expect(await fits(), `at ${width}`).toBe(0);
    await expect(page.getByRole("button", { name: "Menu" })).toBeVisible({ visible: width < 860 });
  }
  await page.emulateMedia({ reducedMotion: "reduce" });
  const moving = await page.evaluate(() => [...document.querySelectorAll("*")].filter((one) => getComputedStyle(one).transitionDuration.split(",").some((time) => parseFloat(time) > 0)).length);
  expect(moving).toBe(0);
});

test("an owner is told when a part of Upstoro does not answer", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  const note = page.locator(".service-note");
  await expect(note).toHaveCount(0);
  await page.route("**/api/v1/notes", (route) => route.fulfill({ json: { trouble: ["text", "mail", "unknown"] } }));
  await page.reload();
  await expect(note).toHaveCount(2); // a name without words is not shown
  await expect(note.first()).toContainText("Your work is saved");
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    for (const colorScheme of ["dark", "light"] as const) {
      await page.emulateMedia({ colorScheme });
      const found = await new AxeBuilder({ page }).include(".service-note").withTags(["wcag2a", "wcag2aa"]).analyze();
      expect(found.violations.map((one) => one.id)).toEqual([]);
    }
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(extra).toBe(0);
    if (width !== 768) await page.screenshot({ path: `test-results/note-${width}.png` });
  }
  await page.unroute("**/api/v1/notes");
  await page.reload();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  await expect(note).toHaveCount(0);
});
